param([switch]$LocalOnly)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing, System.Net.Http
[Windows.Forms.Application]::EnableVisualStyles()
. (Join-Path $PSScriptRoot 'Windows-Common.ps1')

$projectPath = Split-Path -Parent $PSScriptRoot
$startPath = Join-Path $PSScriptRoot 'Start-Vacuula.ps1'
$powershell = Join-Path $PSHOME 'powershell.exe'
$logs = Join-Path $projectPath '.tools\windows'
$startup = [Environment]::GetFolderPath('Startup')
$linkPath = Join-Path $startup 'D3 di YNA - Server locale.lnk'
$launcherLock = Enter-VacuulaMutex $projectPath 'launcher' 0
if (-not $launcherLock) { return }

$form = [Windows.Forms.Form]::new()
$form.Text = 'D3 di YNA'
$form.ClientSize = [Drawing.Size]::new(460, 243)
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$form.StartPosition = 'CenterScreen'
$form.AutoScaleDimensions = [Drawing.SizeF]::new(96, 96)
$form.AutoScaleMode = 'Dpi'
$form.Font = [Drawing.Font]::new('Segoe UI', 10)

$networkLabel = [Windows.Forms.Label]::new()
$networkLabel.Text = 'Indirizzo del PC sulla rete di casa'
$networkLabel.SetBounds(18, 15, 424, 22)
$addresses = [Windows.Forms.ComboBox]::new()
$addresses.DropDownStyle = 'DropDownList'
$addresses.AccessibleName = $networkLabel.Text
$addresses.SetBounds(18, 42, 424, 28)
$url = [Windows.Forms.TextBox]::new()
$url.ReadOnly = $true
$url.AccessibleName = 'Indirizzo del pannello per il cellulare'
$url.SetBounds(18, 79, 424, 27)
$status = [Windows.Forms.Label]::new()
$status.SetBounds(18, 113, 424, 44)
$button = [Windows.Forms.Button]::new()
$button.Text = 'Avvia server'
$button.SetBounds(18, 158, 424, 39)
$autoStart = [Windows.Forms.CheckBox]::new()
$autoStart.Text = "Avvia all'accesso a Windows"
$autoStart.SetBounds(18, 208, 300, 24)
$autoStart.Checked = -not $LocalOnly -and [bool](Get-VacuulaStartupAddress $linkPath $startPath $powershell)
$autoStart.Enabled = -not $LocalOnly
$logLink = [Windows.Forms.LinkLabel]::new()
$logLink.Text = 'Apri i log'
$logLink.SetBounds(361, 210, 81, 23)
$logLink.Visible = Test-Path -LiteralPath $logs -PathType Container
$logLink.Add_LinkClicked({ Invoke-Item -LiteralPath $logs })
$form.Controls.AddRange(@($networkLabel, $addresses, $url, $status, $button, $autoStart, $logLink))
$form.AcceptButton = $button

$httpHandler = [Net.Http.HttpClientHandler]::new()
$httpHandler.UseProxy = $false
$httpHandler.AllowAutoRedirect = $false
$http = [Net.Http.HttpClient]::new($httpHandler)
$http.Timeout = [TimeSpan]::FromSeconds(1)
$state = @{ Probe = $null; Ready = $false; Process = $null; OpenOnReady = $false
    Deadline = [DateTime]::MinValue; NextProbe = [DateTime]::MinValue; UpdatingShortcut = $false }

$addresses.Add_SelectedIndexChanged({
    $state.Probe = $null
    $state.NextProbe = [DateTime]::MinValue
    $state.Ready = $false
    $state.Process = $null
    $state.OpenOnReady = $false
    $url.Text = if ($addresses.SelectedItem) { 'http://{0}:8050/' -f $addresses.SelectedItem } else { '' }
    $status.Text = if ($url.Text) { 'Usa questo indirizzo anche sul cellulare.' } else { '' }
    $button.Text = 'Avvia server'
})

function Find-LanAddresses {
    $available = if ($LocalOnly) { @('127.0.0.1') } else { @(Get-VacuulaLanAddresses) }
    $addresses.Items.Clear()
    foreach ($ip in $available) { [void]$addresses.Items.Add($ip) }
    $preferred = Get-VacuulaStartupAddress $linkPath $startPath $powershell
    if ($preferred -and $addresses.Items.Contains($preferred)) {
        $addresses.SelectedItem = $preferred
    } elseif ($addresses.Items.Count -eq 1) {
        $addresses.SelectedIndex = 0
    } elseif ($addresses.Items.Count -gt 1) {
        $status.Text = 'Scegli l''indirizzo Ethernet o Wi-Fi usato dal D3.'
    } else {
        $status.Text = 'Collega il PC alla rete di casa.'
        $button.Text = 'Rileva rete'
    }
}

$autoStart.Add_CheckedChanged({
    if ($state.UpdatingShortcut) { return }
    try {
        if ($autoStart.Checked) {
            $ip = $addresses.SelectedItem
            if (-not $ip) { throw 'Scegli prima un indirizzo di rete.' }
            Set-VacuulaStartupShortcut $linkPath $startPath $powershell $ip
        } else {
            Set-VacuulaStartupShortcut $linkPath $startPath $powershell ''
        }
    } catch {
        $status.Text = $_.Exception.Message
        $state.UpdatingShortcut = $true
        $autoStart.Checked = [bool](Get-VacuulaStartupAddress $linkPath $startPath $powershell)
        $state.UpdatingShortcut = $false
    }
})

$button.Add_Click({
    if ($state.Ready) { Start-Process $url.Text; return }
    if (-not $url.Text) { Find-LanAddresses; return }
    try {
        New-Item -ItemType Directory -Force -Path $logs | Out-Null
        $arguments = '-NoProfile -ExecutionPolicy Bypass -File "{0}" -ServerIP {1}' -f $startPath, $addresses.SelectedItem
        if ($LocalOnly) { $arguments += ' -LocalOnly' }
        $launchParameters = @{
            FilePath = $powershell
            ArgumentList = $arguments
            WindowStyle = 'Hidden'
            PassThru = $true
            WorkingDirectory = $projectPath
            RedirectStandardOutput = Join-Path $logs 'launcher.log'
            RedirectStandardError = Join-Path $logs 'launcher-error.log'
        }
        $state.Process = Start-Process @launchParameters
        $state.Deadline = (Get-Date).AddMinutes(15)
        $state.NextProbe = [DateTime]::MinValue
        $state.OpenOnReady = $true
        $button.Enabled = $false
        $addresses.Enabled = $false
        $logLink.Visible = $true
        $status.Text = 'Avvio in corso. Il primo avvio puo richiedere qualche minuto.'
    } catch {
        $status.Text = $_.Exception.Message
    }
})

$timer = [Windows.Forms.Timer]::new()
$timer.Interval = 700
$timer.Add_Tick({
    if (-not $url.Text -or (Get-Date) -lt $state.NextProbe) { return }
    if ($null -eq $state.Probe) {
        $state.Probe = $http.GetStringAsync($url.Text + 'api/server')
        return
    }
    if (-not $state.Probe.IsCompleted) { return }

    $ready = $false
    try {
        $info = $state.Probe.GetAwaiter().GetResult() | ConvertFrom-Json
        $ready = $info.version -like '*+d3' -and $info.gen3_port -eq 335
    } catch {
        # A closed port is expected before setup and while the server is stopped.
    } finally { $state.Probe = $null }

    if ($ready) {
        $state.Ready = $true
        $state.NextProbe = (Get-Date).AddSeconds(30)
        $button.Text = 'Apri pannello'
        $button.Enabled = $true
        $addresses.Enabled = $true
        $status.Text = 'Server attivo. Apri questo indirizzo dal cellulare sulla stessa rete.'
        if ($state.OpenOnReady) {
            $state.OpenOnReady = $false
            Start-Process $url.Text
        }
    } elseif ($state.Ready) {
        $state.Ready = $false
        $button.Text = 'Avvia server'
        $status.Text = 'Server non raggiungibile.'
    } elseif ($state.OpenOnReady -and ($state.Process.HasExited -or (Get-Date) -ge $state.Deadline)) {
        $state.OpenOnReady = $false
        $button.Enabled = $true
        $addresses.Enabled = $true
        $status.Text = 'Il server non risponde. Apri i log per i dettagli.'
    }
})

try {
    Find-LanAddresses
    $timer.Start()
    [void]$form.ShowDialog()
} finally {
    $timer.Dispose()
    $http.Dispose()
    $form.Dispose()
    $launcherLock.ReleaseMutex()
    $launcherLock.Dispose()
}
