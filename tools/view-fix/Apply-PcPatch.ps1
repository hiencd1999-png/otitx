param([switch]$Stage, [switch]$ApplyPending)
$ErrorActionPreference = 'Stop'
$CodeRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
. (Join-Path (Join-Path $CodeRoot 'tools') 'RuntimePaths.ps1')
$Root = Get-OtisTXRuntimeRoot $CodeRoot
$App = Join-Path $Root 'data\app\OtisTX-changer.jar'
$Pending = Join-Path $Root 'data\app\OtisTX-changer-view.pending.jar'
$PendingRecord = Join-Path $Root 'data\app\view-pending.json'
function Sha([string]$Path) { return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }
if ($Stage) {
    $Build = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'dist\PC-BUILD.json') -Raw | ConvertFrom-Json
    $Source = Join-Path $PSScriptRoot 'dist\OtisTX-changer-view.jar'
    if ((Sha $Source) -ne $Build.jarSha256) { throw 'Patched PC JAR hash mismatch.' }
    $CurrentHash = Sha $App
    if ($CurrentHash -eq $Build.jarSha256) { Write-Output 'View PC patch is already active on disk.'; return }
    if ($CurrentHash -ne $Build.sourceSha256) { throw 'PC JAR baseline changed; refusing to overwrite it.' }
    Copy-Item -LiteralPath $Source -Destination $Pending -Force
    if ((Sha $Pending) -ne $Build.jarSha256) { throw 'Staged JAR readback mismatch.' }
    [pscustomobject]@{ sourceSha256=$Build.sourceSha256; jarSha256=$Build.jarSha256 } | ConvertTo-Json | Set-Content -LiteralPath $PendingRecord -Encoding UTF8
    Write-Output 'View PC patch staged for the next tool launch.'
}
if (-not $ApplyPending -or -not (Test-Path -LiteralPath $PendingRecord)) { return }
$Record = Get-Content -LiteralPath $PendingRecord -Raw | ConvertFrom-Json
$CurrentHash = Sha $App
if ($CurrentHash -ne $Record.jarSha256) {
    if ($CurrentHash -ne $Record.sourceSha256 -or (Sha $Pending) -ne $Record.jarSha256) { throw 'Pending View patch baseline/hash mismatch.' }
    $Running = @(Get-CimInstance Win32_Process | Where-Object {
        $_.Name -match '^javaw?\.exe$' -and $_.CommandLine -and $_.CommandLine.Contains('-Dpchanger.root=' + $Root)
    })
    if ($Running.Count) { throw 'Close the current OtisTX tool before opening it again to apply the View update.' }
    $Backups = Join-Path $Root 'data\app\backups'
    New-Item -ItemType Directory -Path $Backups -Force | Out-Null
    $Backup = Join-Path $Backups ('view-' + $Record.sourceSha256 + '.jar')
    if (-not (Test-Path -LiteralPath $Backup)) { Copy-Item -LiteralPath $App -Destination $Backup }
    if ((Sha $Backup) -ne $Record.sourceSha256) { throw 'PC rollback backup mismatch.' }
    [IO.File]::Replace($Pending, $App, $Backup)
    if ((Sha $App) -ne $Record.jarSha256) { throw 'Installed PC JAR readback mismatch.' }
}
$SumsPath = Join-Path $Root 'SHA256SUMS.json'
if (Test-Path -LiteralPath $SumsPath) {
    $Sums = Get-Content -LiteralPath $SumsPath -Raw | ConvertFrom-Json
    $Sums.pcJarSha256 = $Record.jarSha256
    foreach ($Entry in $Sums.files) {
        if ($Entry.path -eq 'data/app/OtisTX-changer.jar' -or $Entry.path -eq 'data\app\OtisTX-changer.jar') {
            $Entry.sha256 = $Record.jarSha256
            $Entry.bytes = (Get-Item -LiteralPath $App).Length
        }
    }
    $Sums | ConvertTo-Json -Depth 80 | Set-Content -LiteralPath $SumsPath -Encoding UTF8
}
[pscustomobject]@{ deployed=$true; jarSha256=$Record.jarSha256; applied=(Get-Date).ToString('o') } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'dist\PC-DEPLOYED.json') -Encoding UTF8
Remove-Item -LiteralPath $PendingRecord
Write-Output 'View PC update applied and verified.'
