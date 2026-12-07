$ErrorActionPreference = 'Stop'
$projectPath = Split-Path -Parent $PSScriptRoot
$uvPath = Join-Path $projectPath '.tools\bin\uv.exe'

if (-not (Test-Path -LiteralPath $uvPath)) {
    & python -m pip install --target (Join-Path $projectPath '.tools') uv==0.13.10
    if ($LASTEXITCODE -ne 0) { throw 'Installazione di uv non riuscita.' }
}

Push-Location $projectPath
try {
    & $uvPath sync --project server --python 3.14 --no-dev --group diagnostics --locked
    if ($LASTEXITCODE -ne 0) { throw 'Preparazione Python non riuscita.' }
    & (Join-Path $projectPath 'server\.venv\Scripts\python.exe') (Join-Path $PSScriptRoot 'prepare_windows.py')
    if ($LASTEXITCODE -ne 0) { throw 'Preparazione del certificato non riuscita.' }
    Push-Location (Join-Path $projectPath 'server')
    try {
        & (Join-Path $projectPath 'server\.venv\Scripts\python.exe') -m alembic upgrade head
        if ($LASTEXITCODE -ne 0) { throw 'Preparazione del database non riuscita.' }
    } finally { Pop-Location }
    Push-Location (Join-Path $projectPath 'app')
    try {
        & pnpm install --frozen-lockfile
        if ($LASTEXITCODE -ne 0) { throw 'Installazione web app non riuscita.' }
        # The upstream repository currently has pre-existing TypeScript errors.
        # Use the production Vite build documented in README-D3.md.
        & pnpm exec vite build
        if ($LASTEXITCODE -ne 0) { throw 'Compilazione web app non riuscita.' }
    } finally { Pop-Location }
    $webPath = Join-Path $projectPath 'server\web'
    New-Item -ItemType Directory -Force -Path $webPath | Out-Null
    Copy-Item -Path (Join-Path $projectPath 'app\dist\*') -Destination $webPath -Recurse -Force
    Write-Output 'Preparazione completata. Avvia Avvia-Vacuula.cmd.'
} finally { Pop-Location }
