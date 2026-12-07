$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$Installer = Join-Path $Root 'OtisTX-S9-EXP1\BoCai\Install-OtisTX.ps1'
$Tokens = $null; $Errors = $null
$Ast = [Management.Automation.Language.Parser]::ParseFile($Installer, [ref]$Tokens, [ref]$Errors)
if ($Errors.Count) { throw 'Installer parse failed.' }
$Function = @($Ast.FindAll({param($Node) $Node -is [Management.Automation.Language.FunctionDefinitionAst]}, $false) | Where-Object Name -eq 'Assert-AndroidVisualDefaults')
if ($Function.Count -ne 1) { throw 'Expected one visual defaults check.' }
. ([ScriptBlock]::Create($Function[0].Extent.Text))
function Write-Step([string]$Message) {}
$script:Wallpaper = '/product/etc/wallpaper.png'
$script:Component = 'com.android.systemui/com.android.systemui.ImageWallpaper'
$script:BadHash = $false
function Invoke-Device([string[]]$Arguments) {
    if ($Arguments[1] -eq 'getprop') {
        if ($Arguments[2] -eq 'ro.config.wallpaper') { return [pscustomobject]@{Output=$script:Wallpaper} }
        if ($Arguments[2] -eq 'ro.config.wallpaper_component') { return [pscustomobject]@{Output=$script:Component} }
    }
    if ($Arguments[1] -eq 'sha256sum') {
        $Asset = $Arguments[2]
        if ($script:BadHash) { return [pscustomobject]@{Output=('0'*64)+'  '+$Asset} }
        if ($Asset -eq '/product/etc/wallpaper.png') { return [pscustomobject]@{Output='bf19a09a6a8ad232407c8d3291a2a9ffadd08270be2ee03e1007aa5092c11557  '+$Asset} }
        if ($Asset -eq '/product/media/bootanimation.zip') { return [pscustomobject]@{Output='183d8fa4ecb921de28123317079b2b06161321bf284e53d47e826ab0ad73fd90  '+$Asset} }
    }
    throw ('Unexpected read-only backend command: '+($Arguments -join ' '))
}
Assert-AndroidVisualDefaults
foreach ($Failure in @('old-path','wrong-component','bad-hash')) {
    $script:Wallpaper = '/product/etc/wallpaper.png'
    $script:Component = 'com.android.systemui/com.android.systemui.ImageWallpaper'
    $script:BadHash = $false
    if ($Failure -eq 'old-path') { $script:Wallpaper = '/product/etc/otistx/wallpaper.png' }
    if ($Failure -eq 'wrong-component') { $script:Component = 'incorrect/component' }
    if ($Failure -eq 'bad-hash') { $script:BadHash = $true }
    $Rejected = $false
    try { Assert-AndroidVisualDefaults } catch { $Rejected = $true }
    if (-not $Rejected) { throw "Backend accepted $Failure" }
}
Write-Output 'PASS: actual visual backend accepts neutral wallpaper and rejects old path, wrong component and altered asset; no device access'
