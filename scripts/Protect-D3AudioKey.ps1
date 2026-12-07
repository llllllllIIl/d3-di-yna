param([Parameter(Mandatory = $true)][string]$LiteralPath)
$ErrorActionPreference = 'Stop'

# Only a single, already-created private-key file is changed. No UAC or key data.
$audioFile = Get-Item -LiteralPath $LiteralPath -Force
if ($audioFile.PSIsContainer -or ($audioFile.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'La chiave audio deve essere un file regolare.'
}
$audioUser = [Security.Principal.WindowsIdentity]::GetCurrent().User
$audioAcl = Get-Acl -LiteralPath $audioFile.FullName
$audioAcl.SetAccessRuleProtection($true, $false)
foreach ($audioRule in @($audioAcl.GetAccessRules($true, $false, [Security.Principal.SecurityIdentifier]))) {
    [void]$audioAcl.RemoveAccessRuleAll($audioRule)
}
$audioAcl.SetOwner($audioUser)
$audioAcl.SetAccessRule([Security.AccessControl.FileSystemAccessRule]::new($audioUser, 'FullControl', 'Allow'))
Set-Acl -LiteralPath $audioFile.FullName -AclObject $audioAcl

$audioFinalAcl = Get-Acl -LiteralPath $audioFile.FullName
$audioRules = @($audioFinalAcl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier]))
if (-not $audioFinalAcl.AreAccessRulesProtected -or $audioRules.Count -ne 1 -or
    $audioRules[0].IdentityReference.Value -ne $audioUser.Value -or
    $audioRules[0].AccessControlType -ne [Security.AccessControl.AccessControlType]::Allow -or
    $audioRules[0].FileSystemRights -ne [Security.AccessControl.FileSystemRights]::FullControl -or
    $audioFinalAcl.GetOwner([Security.Principal.SecurityIdentifier]).Value -ne $audioUser.Value) {
    throw 'Impossibile verificare i permessi privati della chiave audio.'
}
