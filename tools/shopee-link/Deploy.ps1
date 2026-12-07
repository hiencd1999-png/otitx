param([switch]$Restart)
$ErrorActionPreference='Stop'
$CodeRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
. (Join-Path (Join-Path $CodeRoot 'tools') 'RuntimePaths.ps1')
$Root = Get-OtisTXRuntimeRoot $CodeRoot
$BuildPath=Join-Path $PSScriptRoot 'dist\BUILD.json'
$Build=Get-Content -LiteralPath $BuildPath -Raw | ConvertFrom-Json
$Source=Join-Path $PSScriptRoot 'dist\OtisTX-changer-shopee-link.jar'
$App=Join-Path $Root 'data\app\OtisTX-changer.jar'
function Sha([string]$Path) { (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }
if ((Sha $Source) -ne $Build.jarSha256) { throw 'Shopee link build hash mismatch.' }
if ((Sha $App) -ne $Build.sourceSha256) { throw 'Runtime JAR changed since build; refusing replacement.' }
$Running=@(Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^javaw?\.exe$' -and $_.CommandLine -and $_.CommandLine.Contains('-Dpchanger.root='+$Root) -and $_.CommandLine.Contains('com.example.fxproject.ext.OriginalLauncher') })
if ($Running.Count -and -not $Restart) { throw 'Tool is open; close it before updating.' }
$Recent=Get-ChildItem -LiteralPath (Join-Path $Root 'data\extended\logs') -File | Where-Object { $_.Name -match '^(change-session|restore|backup|shopee-auto)-.*\.log$' -and $_.LastWriteTime -gt (Get-Date).AddHours(-1) }
foreach ($File in $Recent) {
    if ((Get-Content -LiteralPath $File.FullName -Tail 1) -notmatch '\bEND (SUCCESS|FAILED|INCOMPLETE)') { throw "An operation may still be running: $($File.Name). Update postponed." }
}
foreach ($Process in $Running) { Stop-Process -Id $Process.ProcessId -Force }
$Backups=Join-Path $Root 'data\app\backups'
New-Item -ItemType Directory -Path $Backups -Force | Out-Null
$Backup=Join-Path $Backups ('shopee-link-'+$Build.sourceSha256+'.jar')
if (-not (Test-Path -LiteralPath $Backup)) { Copy-Item -LiteralPath $App -Destination $Backup }
if ((Sha $Backup) -ne $Build.sourceSha256) { throw 'Rollback backup hash mismatch.' }
$Pending=Join-Path $Root 'data\app\OtisTX-changer-shopee-link.pending.jar'
Copy-Item -LiteralPath $Source -Destination $Pending -Force
[IO.File]::Replace($Pending,$App,$Backup)
if ((Sha $App) -ne $Build.jarSha256) { throw 'Installed JAR readback mismatch.' }
$SumsFile=Join-Path $Root 'SHA256SUMS.json'
$Sums=Get-Content -LiteralPath $SumsFile -Raw | ConvertFrom-Json
$Sums.pcJarSha256=$Build.jarSha256
foreach ($Entry in $Sums.files) { if ($Entry.path.Replace('\','/') -eq 'data/app/OtisTX-changer.jar') { $Entry.sha256=$Build.jarSha256; $Entry.bytes=(Get-Item -LiteralPath $App).Length } }
$Sums | ConvertTo-Json -Depth 80 | Set-Content -LiteralPath $SumsFile -Encoding UTF8
$Build.deployed=$true
$Build | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $BuildPath -Encoding UTF8
if ($Restart) { & (Join-Path $CodeRoot 'tools\Start-OtisTX-changer.ps1') -Background }
Write-Output 'Shopee single-link button installed and verified.'
