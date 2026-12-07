param(
    [string]$CodeRoot = (Split-Path -Parent $PSScriptRoot),
    [Parameter(Mandatory=$true)][string]$RuntimeRoot,
    [switch]$Apply
)
$ErrorActionPreference = 'Stop'
$CodeRoot = [IO.Path]::GetFullPath($CodeRoot).TrimEnd('\')
$RuntimeRoot = [IO.Path]::GetFullPath($RuntimeRoot).TrimEnd('\')
if ($RuntimeRoot -eq $CodeRoot -or $RuntimeRoot.StartsWith($CodeRoot + '\', [StringComparison]::OrdinalIgnoreCase) -or $CodeRoot.StartsWith($RuntimeRoot + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Choose a separate runtime directory outside the source tree.'
}
if (Test-Path -LiteralPath $RuntimeRoot) { throw 'Runtime destination already exists; no data was moved.' }
if (Test-Path -LiteralPath (Join-Path $CodeRoot 'runtime.local.json')) { throw 'Source already has a runtime configuration.' }
$Plan = @()
foreach ($Relative in @('data','apk','backup','BaoCao-May','cookies.txt','android_info.txt','release')) {
    $Path = Join-Path $CodeRoot $Relative
    if (Test-Path -LiteralPath $Path) { $Plan += [pscustomobject]@{source=$Path;target=(Join-Path $RuntimeRoot $Relative)} }
}
if (Test-Path -LiteralPath (Join-Path $CodeRoot '.local')) {
    $Plan += [pscustomobject]@{source=(Join-Path $CodeRoot '.local');target=(Join-Path $RuntimeRoot 'source-history')}
}
$InstallerLogs = Join-Path $CodeRoot 'OtisTX-S9-EXP1\BoCai\Logs'
if (Test-Path -LiteralPath $InstallerLogs) { $Plan += [pscustomobject]@{source=$InstallerLogs;target=(Join-Path $RuntimeRoot 'reports\installer')} }
foreach ($Module in Get-ChildItem -LiteralPath (Join-Path $CodeRoot 'tools') -Directory) {
    foreach ($Name in @('work','dist')) {
        $Path = Join-Path $Module.FullName $Name
        if (Test-Path -LiteralPath $Path) {
            $Relative = $Path.Substring($CodeRoot.Length + 1)
            $Plan += [pscustomobject]@{source=$Path;target=(Join-Path (Join-Path $RuntimeRoot 'legacy-builds') $Relative)}
        }
    }
}
foreach ($Entry in $Plan) {
    $Source = [IO.Path]::GetFullPath($Entry.source)
    $Target = [IO.Path]::GetFullPath($Entry.target)
    if (-not $Source.StartsWith($CodeRoot + '\', [StringComparison]::OrdinalIgnoreCase) -or -not $Target.StartsWith($RuntimeRoot + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Migration path escapes its named root.' }
    $Items = @(Get-Item -LiteralPath $Source -Force)
    if ($Items[0].PSIsContainer) { $Items += @(Get-ChildItem -LiteralPath $Source -Force -Recurse) }
    if (@($Items | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint }).Count) { throw 'Refusing a linked migration subtree.' }
}
if (-not $Apply) {
    [pscustomobject]@{preview=$true;items=$Plan.Count;runtime=$RuntimeRoot;paths=$Plan} | ConvertTo-Json -Depth 6
    return
}
$Running = @(Get-CimInstance Win32_Process | Where-Object {
    $_.Name -match '^javaw?\.exe$' -and $_.CommandLine -and ($_.CommandLine.Contains('-Dpchanger.root=' + $CodeRoot) -or $_.CommandLine.Contains((Join-Path $CodeRoot 'data\app\OtisTX-changer.jar')))
})
if ($Running.Count) { throw 'Close OtisTX before migration; no process was stopped and no data was moved.' }
function FileDigest([string]$Path) {
    $Stream = [IO.File]::OpenRead($Path)
    $Hash = [Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($Hash.ComputeHash($Stream))).Replace('-','').ToLowerInvariant() }
    finally { $Stream.Dispose(); $Hash.Dispose() }
}
$Files = @()
foreach ($Entry in $Plan) {
    $Item = Get-Item -LiteralPath $Entry.source -Force
    $Children = if ($Item.PSIsContainer) { @(Get-ChildItem -LiteralPath $Entry.source -File -Recurse -Force) } else { @($Item) }
    foreach ($File in $Children) {
        $Destination = if ($Item.PSIsContainer) { Join-Path $Entry.target ($File.FullName.Substring($Entry.source.Length + 1)) } else { $Entry.target }
        $Files += [pscustomobject]@{source=$File.FullName;target=$Destination;sha256=(FileDigest $File.FullName);bytes=$File.Length}
    }
}
New-Item -ItemType Directory -Path $RuntimeRoot | Out-Null
$Moved = @()
try {
    Copy-Item -LiteralPath (Join-Path $CodeRoot 'SHA256SUMS.json') -Destination (Join-Path $RuntimeRoot 'SHA256SUMS.json')
    foreach ($Entry in $Plan) {
        New-Item -ItemType Directory -Path (Split-Path -Parent $Entry.target) -Force | Out-Null
        Move-Item -LiteralPath $Entry.source -Destination $Entry.target
        $Moved += $Entry
    }
    foreach ($File in $Files) {
        if ((FileDigest $File.target) -ne $File.sha256) { throw 'Migrated file checksum mismatch.' }
    }
    foreach ($Pair in @(@('tools\random-contacts\work\contacts-local.p12','contacts-local.p12'),@('tools\shopee-audit\work\measurement\local-measurement.p12','local-measurement.p12'))) {
        $OldKey = Join-Path (Join-Path $RuntimeRoot 'legacy-builds') $Pair[0]
        if (Test-Path -LiteralPath $OldKey -PathType Leaf) {
            $Keys = Join-Path $RuntimeRoot 'private\keys'
            New-Item -ItemType Directory -Path $Keys -Force | Out-Null
            Copy-Item -LiteralPath $OldKey -Destination (Join-Path $Keys $Pair[1])
        }
    }
    $Record = [ordered]@{schemaVersion=1;status='verified';sourceRoot=$CodeRoot;runtimeRoot=$RuntimeRoot;files=$Files;moves=$Plan}
    $Record | ConvertTo-Json -Depth 7 | Set-Content -LiteralPath (Join-Path $RuntimeRoot 'migration.json') -Encoding UTF8
    [IO.File]::WriteAllText((Join-Path $CodeRoot 'runtime.local.json'), (@{schemaVersion=1;runtimeRoot=$RuntimeRoot} | ConvertTo-Json), [Text.UTF8Encoding]::new($false))
    [pscustomobject]@{movedDirectoriesAndFiles=$Moved.Count;verifiedFiles=$Files.Count;runtime=$RuntimeRoot} | ConvertTo-Json
} catch {
    for ($Index=$Moved.Count-1;$Index -ge 0;$Index--) {
        $Entry=$Moved[$Index]
        if ((Test-Path -LiteralPath $Entry.target) -and -not (Test-Path -LiteralPath $Entry.source)) {
            Move-Item -LiteralPath $Entry.target -Destination $Entry.source
        }
    }
    throw
}
