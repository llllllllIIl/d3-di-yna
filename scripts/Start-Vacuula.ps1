param([switch]$LocalOnly, [string]$ServerIP, [switch]$AtSignIn)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Windows-Common.ps1')
$projectPath = Split-Path -Parent $PSScriptRoot
$serverPath = Join-Path $projectPath 'server'
$startLock = Enter-VacuulaMutex $projectPath 'server' 0
if (-not $startLock) {
    Write-Output 'Il server di questa cartella e gia avviato o in preparazione.'
    return
}

$transcriptStarted = $false
try {
    if ($AtSignIn) {
        $logs = Join-Path $projectPath '.tools\windows'
        New-Item -ItemType Directory -Force -Path $logs | Out-Null
        Start-Transcript -Path (Join-Path $logs 'signin.log') | Out-Null
        $transcriptStarted = $true
    }
    if ($LocalOnly) { $ServerIP = '127.0.0.1' }
    $networkDeadline = (Get-Date).AddSeconds(30)
    do {
        if (-not $ServerIP) {
            $homeAddresses = @(Get-VacuulaLanAddresses)
            if ($homeAddresses.Count -eq 1) { $ServerIP = $homeAddresses[0] }
        }
        $serverAddress = $null
        if ($ServerIP) {
            $serverAddress = Get-NetIPAddress -IPAddress $ServerIP -AddressFamily IPv4 -ErrorAction SilentlyContinue |
                Where-Object { $_.IPAddress -eq $ServerIP -and $_.AddressState -eq 'Preferred' }
        }
        if ($serverAddress -or -not $AtSignIn -or (Get-Date) -ge $networkDeadline) { break }
        Start-Sleep -Seconds 1
    } while ($true)
    if (-not $ServerIP) { throw 'Scegli l''indirizzo Ethernet o Wi-Fi nel launcher o usa -ServerIP.' }
    if (-not $serverAddress) { throw 'L''indirizzo ServerIP non e disponibile su questo PC.' }

    $occupied = Get-NetTCPConnection -LocalPort 335, 8050 -State Listen -ErrorAction SilentlyContinue |
        Where-Object LocalAddress -in @($ServerIP, '0.0.0.0', '::') |
        Select-Object -First 1
    if ($occupied) { throw "La porta $($occupied.LocalPort) e gia in uso su questo indirizzo." }

    if (-not (Test-VacuulaPrepared $serverPath)) {
        & (Join-Path $PSScriptRoot 'Prepare-Windows.ps1')
    }
    $env:HOST_IP = $ServerIP
    $env:GEN3_ENABLED = 'True'
    $env:GEN4_ENABLED = 'False'
    $env:GEN3_PORT = '335'
    $env:VACUULA_PORT = '8050'
    $env:TZ = 'Europe/Rome'
    $env:MDNS_ENABLED = if ($LocalOnly) { 'False' } else { 'True' }
    $env:PYTHONUNBUFFERED = '1'

    Write-Output ('Pannello D3 di YNA http://{0}:8050/' -f $ServerIP)
    Push-Location $serverPath
    try {
        $python = Join-Path $serverPath '.venv\Scripts\python.exe'
        & $python -c 'from vacuula_server import main; main()'
        if ($LASTEXITCODE -ne 0) { throw "Il server si e chiuso con codice $LASTEXITCODE." }
    } finally { Pop-Location }
} finally {
    if ($transcriptStarted) { Stop-Transcript | Out-Null }
    $startLock.ReleaseMutex()
    $startLock.Dispose()
}
