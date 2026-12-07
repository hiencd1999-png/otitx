param([switch]$ApplyPending)
$ErrorActionPreference = 'Stop'
$CodeRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
. (Join-Path (Join-Path $CodeRoot 'tools') 'RuntimePaths.ps1')
$Root = Get-OtisTXRuntimeRoot $CodeRoot
$App = Join-Path $Root 'data\app\OtisTX-changer.jar'
$Pending = Join-Path $Root 'data\app\OtisTX-changer-properties.pending.jar'
$RecordPath = Join-Path $Root 'data\app\properties-pending.json'
function Sha([string]$Path) { (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }
if (-not $ApplyPending -or -not (Test-Path -LiteralPath $RecordPath)) { return }
$Record = Get-Content -LiteralPath $RecordPath -Raw | ConvertFrom-Json
$BuildPath = Join-Path $PSScriptRoot 'dist\BUILD.json'
if ($Record.PSObject.Properties.Name -contains 'buildReport') {
    if ($Record.buildReport -notin @('tools/rom-properties-fix/dist/BUILD.json', 'tools/profile-metadata-fix/dist/BUILD.json')) {
        throw 'Unknown properties build report; current JAR preserved.'
    }
    $BuildPath = Join-Path $CodeRoot $Record.buildReport
}
$CurrentHash = Sha $App
if ($CurrentHash -ne $Record.jarSha256) {
    if ($CurrentHash -ne $Record.sourceSha256 -or (Sha $Pending) -ne $Record.jarSha256) {
        throw 'Pending properties update baseline/hash mismatch; current JAR preserved.'
    }
    $Running = @(Get-CimInstance Win32_Process | Where-Object {
        $_.Name -match '^javaw?\.exe$' -and $_.CommandLine -and $_.CommandLine.Contains('-Dpchanger.root=' + $Root)
    })
    if ($Running.Count) { Write-Output 'Properties fix staged; close the tool and open it again to apply it.'; return }
    $Backups = Join-Path $Root 'data\app\backups'
    New-Item -ItemType Directory -Path $Backups -Force | Out-Null
    $Backup = Join-Path $Backups ('rom-properties-' + $Record.sourceSha256 + '.jar')
    if (-not (Test-Path -LiteralPath $Backup)) { Copy-Item -LiteralPath $App -Destination $Backup }
    if ((Sha $Backup) -ne $Record.sourceSha256) { throw 'Properties rollback backup mismatch.' }
    [IO.File]::Replace($Pending, $App, $Backup)
    if ((Sha $App) -ne $Record.jarSha256) { throw 'Installed properties JAR readback mismatch.' }
}
$ManifestPath = Join-Path $Root 'SHA256SUMS.json'
$Manifest = Get-Content -LiteralPath $ManifestPath -Raw | ConvertFrom-Json
$Manifest.pcJarSha256 = $Record.jarSha256
foreach ($Entry in $Manifest.files) {
    if ($Entry.path.Replace('\', '/') -eq 'data/app/OtisTX-changer.jar') {
        $Entry.sha256 = $Record.jarSha256
        if ($Entry.PSObject.Properties.Name -contains 'bytes') { $Entry.bytes = (Get-Item -LiteralPath $App).Length }
        if ($Entry.PSObject.Properties.Name -contains 'size') { $Entry.size = (Get-Item -LiteralPath $App).Length }
    }
}
$Manifest | ConvertTo-Json -Depth 80 | Set-Content -LiteralPath $ManifestPath -Encoding UTF8
if (Test-Path -LiteralPath $BuildPath) {
    $Build = Get-Content -LiteralPath $BuildPath -Raw | ConvertFrom-Json
    if ($Build.jarSha256 -eq $Record.jarSha256) {
        $Build.deployed = $true
        $Build.staged = $false
        $Build | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath $BuildPath -Encoding UTF8
    }
}
Remove-Item -LiteralPath $RecordPath
Write-Output 'Properties update applied and verified.'
