param([Parameter(Mandatory=$true)][string]$BundleRoot)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$BundleRoot=[IO.Path]::GetFullPath($BundleRoot).TrimEnd('\')
$Installer=Join-Path $BundleRoot 'BoCai\Install-OtisTX.ps1'
$Tokens=$null;$ParseErrors=$null
$Ast=[Management.Automation.Language.Parser]::ParseFile($Installer,[ref]$Tokens,[ref]$ParseErrors)
if ($ParseErrors.Count) { throw 'Installer PowerShell parse error.' }
# Load exactly the two read-only checks; do not execute the installer's main body.
foreach ($Name in @('Assert-RecoveryZipFormat','Verify-Bundle')) {
    $Definition=@($Ast.FindAll({param($Node) $Node -is [Management.Automation.Language.FunctionDefinitionAst]},$false) | Where-Object Name -eq $Name)
    if ($Definition.Count -ne 1) { throw "Missing or duplicate validation function: $Name" }
    . ([ScriptBlock]::Create($Definition[0].Extent.Text))
}
function Write-Step([string]$Message) { Write-Host $Message }
$Rom=Join-Path $BundleRoot 'BoCai\RomInstall\OtisTX.zip'
$Assignment=@($Ast.FindAll({param($Node) $Node -is [Management.Automation.Language.AssignmentStatementAst] -and $Node.Left.Extent.Text -eq '$ExpectedRomHash'},$false))
if ($Assignment.Count -ne 1) { throw 'Missing ROM hash assignment.' }
. ([ScriptBlock]::Create($Assignment[0].Extent.Text))
Verify-Bundle
Write-Host 'PASS: actual installer checks completed in StrictMode; no ADB, format, or flash executed.'
