function Get-OtisTXRuntimeRoot([string]$CodeRoot) {
    $CodeRoot = [IO.Path]::GetFullPath($CodeRoot).TrimEnd('\')
    $Configured = $env:OTISTX_RUNTIME_ROOT
    $ConfigPath = Join-Path $CodeRoot 'runtime.local.json'
    if (-not $Configured -and (Test-Path -LiteralPath $ConfigPath -PathType Leaf)) {
        $Configured = (Get-Content -LiteralPath $ConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json).runtimeRoot
    }
    if ($Configured) {
        $Resolved = [IO.Path]::GetFullPath($Configured).TrimEnd('\')
        if ($Resolved -eq $CodeRoot -or $Resolved.StartsWith($CodeRoot + '\', [StringComparison]::OrdinalIgnoreCase)) {
            throw 'Configured runtime must be outside the source checkout.'
        }
        return $Resolved
    }
    if (Test-Path -LiteralPath (Join-Path $CodeRoot 'data\app\OtisTX-changer.jar') -PathType Leaf) { return $CodeRoot }
    return Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'OtisTX'
}
