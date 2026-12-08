function Get-VacuulaLanAddresses {
    # Ignore virtual adapters such as WARP and other VPNs.
    Get-NetAdapter -Physical -ErrorAction SilentlyContinue |
        Where-Object Status -eq 'Up' |
        ForEach-Object { Get-NetIPAddress -InterfaceIndex $_.ifIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue } |
        Where-Object { $_.IPAddress -notmatch '^(127\.|169\.254\.)' -and $_.AddressState -eq 'Preferred' } |
        Select-Object -ExpandProperty IPAddress -Unique
}

function Test-VacuulaPrepared([string]$ServerPath) {
    $files = @('.venv\Scripts\python.exe', 'web\index.html', 'data\vacuula.db',
        'data\ssl\cert.pem', 'data\ssl\privkey.pem', 'src\vacuula_server\_build_version.py')
    foreach ($file in $files) {
        if (-not (Test-Path -LiteralPath (Join-Path $ServerPath $file) -PathType Leaf)) { return $false }
    }
    return $true
}

function Enter-VacuulaMutex([string]$ProjectPath, [string]$Purpose, [int]$TimeoutMs) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try { $hash = $sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($ProjectPath.ToUpperInvariant())) }
    finally { $sha.Dispose() }
    $name = 'Local\D3-di-YNA-' + $Purpose + '-' + [BitConverter]::ToString($hash).Replace('-', '')
    $mutex = [Threading.Mutex]::new($false, $name)
    try {
        if ($mutex.WaitOne($TimeoutMs)) { return $mutex }
    } catch [Threading.AbandonedMutexException] {
        return $mutex
    } catch {
        $mutex.Dispose()
        throw
    }
    $mutex.Dispose()
}

function Get-VacuulaStartupAddress([string]$LinkPath, [string]$StartPath, [string]$PowerShellPath) {
    if (-not (Test-Path -LiteralPath $LinkPath)) { return }
    $link = (New-Object -ComObject 'WScript.Shell').CreateShortcut($LinkPath)
    if ($link.TargetPath -ieq $PowerShellPath -and
        $link.Arguments -match ('-File "' + [regex]::Escape($StartPath) + '" -ServerIP ([0-9.]+) -AtSignIn$')) {
        return $Matches[1]
    }
}

function Set-VacuulaStartupShortcut([string]$LinkPath, [string]$StartPath, [string]$PowerShellPath, [string]$IP) {
    $ownedAddress = Get-VacuulaStartupAddress $LinkPath $StartPath $PowerShellPath
    if (-not $IP) {
        if ($ownedAddress) { Remove-Item -LiteralPath $LinkPath }
        return
    }
    if ((Test-Path -LiteralPath $LinkPath) -and -not $ownedAddress) {
        throw 'Nella cartella di avvio esiste un collegamento di un''altra copia di D3 di YNA.'
    }
    $link = (New-Object -ComObject 'WScript.Shell').CreateShortcut($LinkPath)
    $link.TargetPath = $PowerShellPath
    $link.Arguments = '-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "{0}" -ServerIP {1} -AtSignIn' -f $StartPath, $IP
    $link.WorkingDirectory = Split-Path -Parent (Split-Path -Parent $StartPath)
    $link.Save()
}
