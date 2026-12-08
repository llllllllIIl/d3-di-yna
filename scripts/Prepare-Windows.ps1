$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Windows-Common.ps1')
$projectPath = Split-Path -Parent $PSScriptRoot
$serverPath = Join-Path $projectPath 'server'
$appPath = Join-Path $projectPath 'app'
$toolsPath = Join-Path $projectPath '.tools\windows'

function Expand-VacuulaTool([string]$Url, [string]$Hash, [string]$Directory) {
    $destination = Join-Path $toolsPath $Directory
    $ready = Join-Path $destination '.extracted'
    if (-not (Test-Path -LiteralPath $ready)) {
        $zip = Join-Path $toolsPath ([IO.Path]::GetFileName($Url))
        if (-not (Test-Path -LiteralPath $zip) -or (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $Hash) {
            Write-Host "Scarico $Directory..."
            Invoke-WebRequest -UseBasicParsing -Uri $Url -OutFile $zip
        }
        if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $Hash) {
            throw "Il controllo SHA-256 di $Directory non e riuscito. Riprova il download."
        }
        Expand-Archive -LiteralPath $zip -DestinationPath $destination -Force
        New-Item -Path $ready -ItemType File -Force | Out-Null
    }
    return $destination
}

$setupLock = Enter-VacuulaMutex $projectPath 'setup' 600000
if (-not $setupLock) { throw 'Preparazione in corso in un altro processo. Riprova tra poco.' }
$oldPath = $env:Path
$oldUvDirectory = $env:UV_PYTHON_INSTALL_DIR
$oldUvRegistry = $env:UV_PYTHON_INSTALL_REGISTRY
$oldUvCache = $env:UV_CACHE_DIR
$oldTls = [Net.ServicePointManager]::SecurityProtocol
$ProgressPreference = 'SilentlyContinue'

try {
    [Net.ServicePointManager]::SecurityProtocol = $oldTls -bor [Net.SecurityProtocolType]::Tls12
    New-Item -ItemType Directory -Force -Path $toolsPath | Out-Null
    $architecture = [Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString()
    switch ($architecture) {
        'X64' {
            $uvTarget = 'x86_64-pc-windows-msvc'
            $uvHash = '297b3881fe1adfb922becc2c1613202abb41dc83ea5ff43d472aa087ca1f8683'
            $nodeTarget = 'win-x64'
            $nodeHash = 'dcc60d59a0746999f99064a01c020445d54d84228c691cdbf25b49ac3b59150a'
        }
        'Arm64' {
            $uvTarget = 'aarch64-pc-windows-msvc'
            $uvHash = 'f223bcd3fa010174ffeeb885cc1d5334bb81388640c65baa5b8b42b47017337e'
            $nodeTarget = 'win-arm64'
            $nodeHash = 'a9427139595156ef484e1fb08957676e09d4232368dd1743a2a9f93f3d241b14'
        }
        default { throw 'Serve Windows x64 o ARM64.' }
    }

    $uvVersion = '0.13.10'
    $nodeVersion = '26.13.0'
    $pnpmVersion = '11.25.0'
    $uvRoot = Expand-VacuulaTool "https://github.com/astral-sh/uv/releases/download/$uvVersion/uv-$uvTarget.zip" $uvHash "uv-$uvVersion-$uvTarget"
    $uv = (Get-ChildItem -LiteralPath $uvRoot -Filter 'uv.exe' -File -Recurse | Select-Object -First 1).FullName
    if (-not $uv) { throw 'uv.exe non trovato nella cartella degli strumenti.' }
    $nodeDirectory = "node-v$nodeVersion-$nodeTarget"
    $nodeRoot = Join-Path (Expand-VacuulaTool "https://nodejs.org/dist/v$nodeVersion/$nodeDirectory.zip" $nodeHash $nodeDirectory) $nodeDirectory
    $node = Join-Path $nodeRoot 'node.exe'
    $env:Path = $nodeRoot + ';' + $oldPath
    $pnpmRoot = Join-Path $toolsPath "pnpm-$pnpmVersion"
    $pnpm = Join-Path $pnpmRoot 'node_modules\pnpm\bin\pnpm.mjs'
    if (-not (Test-Path -LiteralPath $pnpm)) {
        Write-Output 'Scarico pnpm...'
        $npm = Join-Path $nodeRoot 'node_modules\npm\bin\npm-cli.js'
        & $node $npm install --prefix $pnpmRoot --cache (Join-Path $toolsPath 'npm-cache') --no-save --ignore-scripts --no-audit --no-fund --registry https://registry.npmjs.org "pnpm@$pnpmVersion"
        if ($LASTEXITCODE -ne 0) { throw 'Preparazione di pnpm non riuscita.' }
    }

    Write-Output 'Preparo Python e il server...'
    $env:UV_PYTHON_INSTALL_DIR = Join-Path $toolsPath 'python'
    $env:UV_PYTHON_INSTALL_REGISTRY = '0'
    $env:UV_CACHE_DIR = Join-Path $toolsPath 'uv-cache'
    & $uv sync --project $serverPath --python 3.14 --managed-python --no-dev --group diagnostics --locked
    if ($LASTEXITCODE -ne 0) { throw 'Preparazione Python non riuscita.' }
    $python = Join-Path $serverPath '.venv\Scripts\python.exe'
    & $python (Join-Path $PSScriptRoot 'prepare_windows.py')
    if ($LASTEXITCODE -ne 0) { throw 'Preparazione del certificato non riuscita.' }
    Push-Location $serverPath
    try {
        & $python -m alembic upgrade head
        if ($LASTEXITCODE -ne 0) { throw 'Preparazione del database non riuscita.' }
    } finally { Pop-Location }

    Write-Output 'Compilo il pannello web...'
    Push-Location $appPath
    try {
        & $node $pnpm install --frozen-lockfile --store-dir (Join-Path $toolsPath 'pnpm-store')
        if ($LASTEXITCODE -ne 0) { throw 'Installazione web app non riuscita.' }
        & $node $pnpm exec vite build
        if ($LASTEXITCODE -ne 0) { throw 'Compilazione web app non riuscita.' }
    } finally { Pop-Location }
    $distPath = Join-Path $appPath 'dist'
    $webPath = Join-Path $serverPath 'web'
    New-Item -ItemType Directory -Force -Path $webPath | Out-Null
    # Publish the entry point last so startup can retry a partial first setup.
    Get-ChildItem -LiteralPath $distPath -Exclude 'index.html' | Copy-Item -Destination $webPath -Recurse -Force
    Copy-Item -LiteralPath (Join-Path $distPath 'index.html') -Destination $webPath -Force
    Write-Output 'Preparazione completata.'
} finally {
    $env:Path = $oldPath
    $env:UV_PYTHON_INSTALL_DIR = $oldUvDirectory
    $env:UV_PYTHON_INSTALL_REGISTRY = $oldUvRegistry
    $env:UV_CACHE_DIR = $oldUvCache
    [Net.ServicePointManager]::SecurityProtocol = $oldTls
    $setupLock.ReleaseMutex()
    $setupLock.Dispose()
}
