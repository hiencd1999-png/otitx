param([switch]$Apply)
$ErrorActionPreference = 'Stop'
$WorkspaceRoot = [IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot)).TrimEnd('\')
$Plan = Get-Content -LiteralPath (Join-Path $WorkspaceRoot 'release\CLEANUP-PLAN.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if ($Plan.workspace -ne $WorkspaceRoot) { throw 'Cleanup workspace mismatch.' }
$Protected = Get-Content -LiteralPath (Join-Path $WorkspaceRoot 'release\PROTECTED-FILES.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$ProtectedPaths = @($Protected | ForEach-Object { [IO.Path]::GetFullPath((Join-Path $WorkspaceRoot $_.path)) })
$Release = Get-Content -LiteralPath (Join-Path $WorkspaceRoot 'release\RELEASE.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if (-not $Release.separatePackages -or -not $Release.extractedPackagesVerified) { throw 'Verified split release required.' }
$DuplicateAudit = Get-Content -LiteralPath (Join-Path $WorkspaceRoot 'release\DUPLICATE-AUDIT.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if (@($DuplicateAudit.unique).Count) { throw 'Old release contains unique files; preserve them before cleanup.' }
$UpdatedSourceFiles = @('README-OtisTX-changer.md', 'tools/package-release.py', 'tools/backup-fix/README.md', 'tools/profile-metadata-fix/README.md', 'tools/rom-properties-fix/README.md',
    'OtisTX-S9-EXP1/BUILD-REPORT.json', 'OtisTX-S9-EXP1/README-CAI-DAT.md', 'OtisTX-S9-EXP1/ROM-SHA256SUMS.json',
    'OtisTX-S9-EXP1/BoCai/Install-OtisTX.ps1', 'OtisTX-S9-EXP1/BoCai/RomInstall/OtisTX.zip', 'OtisTX-S9-EXP1/BoCai/RomInstall/OtisTX.zip.sha256')
foreach ($Different in $DuplicateAudit.different) {
    if ($Different -notin $UpdatedSourceFiles) { throw "Old release has an unreviewed different file: $Different" }
}
foreach ($Artifact in $Release.artifacts) {
    $ArtifactPath = Join-Path $WorkspaceRoot ('release\' + $Artifact.zip)
    if ((Get-FileHash -LiteralPath $ArtifactPath -Algorithm SHA256).Hash.ToLowerInvariant() -ne $Artifact.sha256) { throw "Release checksum mismatch: $ArtifactPath" }
}
function Verify-ProtectedFiles {
    foreach ($Entry in $Protected) {
        $ProtectedPath = Join-Path $WorkspaceRoot $Entry.path
        if ((Get-FileHash -LiteralPath $ProtectedPath -Algorithm SHA256).Hash.ToLowerInvariant() -ne $Entry.sha256) { throw "Protected file changed: $ProtectedPath" }
    }
}
Verify-ProtectedFiles
$Targets = @(foreach ($Entry in $Plan.targets) {
    $TargetPath = [IO.Path]::GetFullPath((Join-Path $WorkspaceRoot $Entry.path))
    if (-not $TargetPath.StartsWith($WorkspaceRoot + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Target escapes workspace.' }
    foreach ($ProtectedPath in $ProtectedPaths) {
        if ($ProtectedPath -eq $TargetPath -or $ProtectedPath.StartsWith($TargetPath + '\', [StringComparison]::OrdinalIgnoreCase)) { throw "Protected file inside target: $TargetPath" }
    }
    $Item = Get-Item -LiteralPath $TargetPath -Force
    if ($Item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Refusing link: $TargetPath" }
    if ($Item.PSIsContainer) {
        $Children = @(Get-ChildItem -LiteralPath $TargetPath -Recurse -Force)
        if (@($Children | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint }).Count) { throw "Refusing linked subtree: $TargetPath" }
        $Files = @($Children | Where-Object { -not $_.PSIsContainer })
    } else { $Files = @($Item) }
    $Bytes = ($Files | Measure-Object Length -Sum).Sum
    if ($Files.Count -ne $Entry.files -or [long]$Bytes -ne [long]$Entry.bytes) { throw "Target inventory changed: $TargetPath" }
    $TargetPath
})
Write-Host "Validated $($Targets.Count) explicit paths inside $WorkspaceRoot."
if (-not $Apply) { Write-Host 'Preview only. No files deleted.'; exit 0 }
# Both archives and all protected files are verified before any deletion.
foreach ($TargetPath in $Targets) { Remove-Item -LiteralPath $TargetPath -Recurse -Force }
Verify-ProtectedFiles
$Plan | Add-Member -NotePropertyName completedUtc -NotePropertyValue ([DateTime]::UtcNow.ToString('o'))
$Plan | Add-Member -NotePropertyName protectedFilesVerified -NotePropertyValue $Protected.Count
$Plan | Add-Member -NotePropertyName deletedFiles -NotePropertyValue (($Plan.targets | Measure-Object files -Sum).Sum)
$Plan | Add-Member -NotePropertyName deletedBytes -NotePropertyValue (($Plan.targets | Measure-Object bytes -Sum).Sum)
$Plan | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $WorkspaceRoot 'release\CLEANUP.json') -Encoding UTF8
Write-Host "Cleanup complete. $($Plan.deletedFiles) files deleted; $($Protected.Count) protected files verified."
