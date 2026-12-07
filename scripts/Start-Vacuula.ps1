param([switch]$LocalOnly, [string]$ServerIP)
$ErrorActionPreference = 'Stop'
$projectPath = Split-Path -Parent $PSScriptRoot
$serverPath = Join-Path $projectPath 'server'
$pythonPath = Join-Path $serverPath '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonPath) -or -not (Test-Path -LiteralPath (Join-Path $serverPath 'web\index.html'))) {
    throw 'Prima esegui Prepara-Vacuula.cmd.'
}
$env:GEN3_ENABLED = 'True'
$env:GEN4_ENABLED = 'False'
$env:GEN3_PORT = '335'
$env:VACUULA_PORT = '8050'
$env:TZ = 'Europe/Rome'
if ($LocalOnly) {
    $ServerIP = '127.0.0.1'
} elseif (-not $ServerIP) {
    # Use the home network, not the default route of WARP or another VPN.
    $homeAddresses = @(Get-NetAdapter -Physical -ErrorAction SilentlyContinue |
        Where-Object { $_.Status -eq 'Up' } |
        ForEach-Object { Get-NetIPAddress -InterfaceIndex $_.ifIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue } |
        Where-Object { $_.IPAddress -notmatch '^(127\.|169\.254\.)' -and $_.AddressState -eq 'Preferred' } |
        Select-Object -ExpandProperty IPAddress -Unique)
    if ($homeAddresses.Count -ne 1) {
        throw 'Indirizzo di casa ambiguo. Avvia con -ServerIP seguito dall''IPv4 Ethernet o Wi-Fi del PC.'
    }
    $ServerIP = $homeAddresses[0]
}
if (-not (Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object { $_.IPAddress -eq $ServerIP })) {
    throw 'L''indirizzo ServerIP non appartiene a questo PC.'
}
$env:HOST_IP = $ServerIP
$env:MDNS_ENABLED = if ($LocalOnly) { 'False' } else { 'True' }

Write-Output ('D3 di YNA sul PC: http://{0}:8050/' -f $ServerIP)
if (-not $LocalOnly) {
    Write-Output ('Dal cellulare sulla stessa rete: http://{0}:8050/' -f $ServerIP)
}
Write-Output 'Il robot deve essere configurato con l''installer ufficiale prima del primo utilizzo.'
Push-Location $serverPath
try { & $pythonPath -c 'from vacuula_server import main; main()' }
finally { Pop-Location }
