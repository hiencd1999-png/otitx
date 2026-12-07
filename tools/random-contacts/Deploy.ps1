param([switch]$Restart)
$ErrorActionPreference='Stop'
$CodeRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
. (Join-Path (Join-Path $CodeRoot 'tools') 'RuntimePaths.ps1')
$Root = Get-OtisTXRuntimeRoot $CodeRoot
$Build=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'dist\BUILD.json') -Raw | ConvertFrom-Json
$Source=Join-Path $PSScriptRoot 'dist\OtisTX-changer-contacts.jar'
$App=Join-Path $Root 'data\app\OtisTX-changer.jar'
function Sha([string]$Path) { (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }
if ((Sha $Source) -ne $Build.jarSha256) { throw 'Contacts build hash mismatch.' }
if ((Sha $App) -ne $Build.sourceSha256) { throw 'Runtime JAR changed since this build; refusing replacement.' }
$Running=@(Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^javaw?\.exe$' -and $_.CommandLine -and $_.CommandLine.Contains('-Dpchanger.root='+$Root) -and $_.CommandLine.Contains('com.example.fxproject.ext.OriginalLauncher') })
if ($Running.Count -and -not $Restart) { throw 'Tool is open. Use -Restart only when all device operations have completed.' }
if ($Running.Count) {
    $Recent=Get-ChildItem -LiteralPath (Join-Path $Root 'data\extended\logs') -Filter 'change-session-*.log' | Where-Object { $_.LastWriteTime -gt (Get-Date).AddMinutes(-20) }
    foreach ($File in $Recent) { if ((Get-Content -LiteralPath $File.FullName -Tail 1) -notmatch '\bEND (SUCCESS|FAILED|INCOMPLETE)') { throw 'A recent Change session has not ended; update postponed.' } }
    foreach ($Process in $Running) { Stop-Process -Id $Process.ProcessId -Force }
}
$Backups=Join-Path $Root 'data\app\backups'
New-Item -ItemType Directory -Path $Backups -Force | Out-Null
$Backup=Join-Path $Backups ('contacts-'+$Build.sourceSha256+'.jar')
if (-not (Test-Path -LiteralPath $Backup)) { Copy-Item -LiteralPath $App -Destination $Backup }
if ((Sha $Backup) -ne $Build.sourceSha256) { throw 'Contacts rollback backup hash mismatch.' }
$Pending=Join-Path $Root 'data\app\OtisTX-changer-contacts.pending.jar'
Copy-Item -LiteralPath $Source -Destination $Pending -Force
[IO.File]::Replace($Pending,$App,$Backup)
if ((Sha $App) -ne $Build.jarSha256) { throw 'Installed JAR readback mismatch.' }
$SumsFile=Join-Path $Root 'SHA256SUMS.json'
$Sums=Get-Content -LiteralPath $SumsFile -Raw | ConvertFrom-Json
$Sums.pcJarSha256=$Build.jarSha256
foreach ($Entry in $Sums.files) { if ($Entry.path.Replace('\','/') -eq 'data/app/OtisTX-changer.jar') { $Entry.sha256=$Build.jarSha256; $Entry.bytes=(Get-Item -LiteralPath $App).Length } }
$Sums | ConvertTo-Json -Depth 80 | Set-Content -LiteralPath $SumsFile -Encoding UTF8
$Build.deployed=$true
$Build | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'dist\BUILD.json') -Encoding UTF8
if ($Restart) { & (Join-Path $CodeRoot 'tools\Start-OtisTX-changer.ps1') -Background }
Write-Output 'Contacts feature installed and verified.'
