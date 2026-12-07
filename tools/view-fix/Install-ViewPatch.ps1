param([string]$Serial, [switch]$Install, [switch]$Rollback)
$ErrorActionPreference = 'Stop'
$CodeRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
. (Join-Path (Join-Path $CodeRoot 'tools') 'RuntimePaths.ps1')
$Root = Get-OtisTXRuntimeRoot $CodeRoot
$Adb = Join-Path $Root 'data\adb\adb.exe'
$Dist = Join-Path $PSScriptRoot 'dist'
$Manifest = Get-Content -LiteralPath (Join-Path $Dist 'ROM-BUILD.json') -Raw | ConvertFrom-Json
$PackageName = if ($Rollback) { 'OtisTX-View-Shopee-S9-ROLLBACK.zip' } else { 'OtisTX-View-Shopee-S9.zip' }
$Record = @($Manifest.packages | Where-Object { $_.file -eq $PackageName })
if ($Record.Count -ne 1) { throw 'Missing unique package manifest record.' }
$Record = $Record[0]
$Package = Join-Path $Dist $PackageName
if ((Get-FileHash -LiteralPath $Package -Algorithm SHA256).Hash.ToLowerInvariant() -ne $Record.sha256) { throw 'Local ZIP hash mismatch.' }
$LogRoot = Join-Path $Root 'data\extended\reports\view-install'
New-Item -ItemType Directory -Path $LogRoot -Force | Out-Null
$Log = Join-Path $LogRoot ((Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + [Guid]::NewGuid().ToString('N').Substring(0,8) + '.log')

function Run-Adb([string[]]$Arguments, [switch]$AllowFailure) {
    $SavedPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $Output = (& $Adb @Arguments 2>&1 | Out-String)
        $Code = $LASTEXITCODE
    } finally { $ErrorActionPreference = $SavedPreference }
    Add-Content -LiteralPath $Log -Value ('ADB ' + ($Arguments -join ' ') + "`r`n" + $Output + "exit=$Code") -Encoding UTF8
    if ($Code -ne 0 -and -not $AllowFailure) { throw "ADB failed: $Output" }
    return [pscustomobject]@{ Code=$Code; Output=$Output.Trim() }
}
function Devices {
    $Result = Run-Adb -Arguments @('devices')
    foreach ($Line in ($Result.Output -split "`r?`n")) {
        if ($Line -match '^(\S+)\s+(device|recovery|offline|unauthorized|sideload)(?:\s|$)') {
            [pscustomobject]@{ Serial=$Matches[1]; State=$Matches[2] }
        }
    }
}
function One-Device {
    $Found = @(Devices)
    if ($Found.Count -ne 1) { throw 'Connect exactly one device before continuing.' }
    if ($Found[0].State -notin @('device','recovery')) { throw "Device state is $($Found[0].State)." }
    return $Found[0]
}
function Device([string[]]$Arguments, [switch]$AllowFailure) {
    return Run-Adb -Arguments (@('-s', $script:Serial) + $Arguments) -AllowFailure:$AllowFailure
}

$Selected = One-Device
if ($Serial -and $Serial -ne $Selected.Serial) { throw 'Selected device does not match -Serial.' }
$Serial = $Selected.Serial
$Twrp = (Device -Arguments @('shell','getprop','ro.twrp.version') -AllowFailure).Output
if (-not $Twrp) {
    $Hash = (Device -Arguments @('shell','sha256sum','/system/framework/services.jar')).Output.Split(' ')[0]
    if ($Hash -ne $Record.expectedServicesSha256 -and $Hash -ne $Record.targetServicesSha256) { throw 'Android services.jar does not match this patch or rollback baseline.' }
}
if (-not $Install) {
    [pscustomobject]@{ Ready=$true; Serial=$Serial; Package=$Package; Sha256=$Record.sha256; Recovery=$Twrp; WillReboot=$false; Log=$Log }
    return
}
if (-not $Twrp) {
    Write-Output 'Rebooting the selected phone into recovery...'
    [void](Device -Arguments @('reboot','recovery'))
    $Deadline = (Get-Date).AddSeconds(180)
    $Twrp = ''
    do {
        Start-Sleep -Seconds 2
        $Found = @(Devices)
        if ($Found.Count -gt 1) { throw 'Multiple devices appeared during recovery transition.' }
        if ($Found.Count -eq 1 -and $Found[0].State -in @('device','recovery')) {
            $Serial = $Found[0].Serial
            $Twrp = (Device -Arguments @('shell','getprop','ro.twrp.version') -AllowFailure).Output
        }
    } while (-not $Twrp -and (Get-Date) -lt $Deadline)
    if (-not $Twrp) { throw 'TWRP did not become ready. No ROM patch was applied.' }
}
$RecoveryDevice = (Device -Arguments @('shell','getprop','ro.product.device')).Output
if ($RecoveryDevice -notin @('starlte','starltexx')) { throw "Wrong recovery device: $RecoveryDevice" }
$Processes = (Device -Arguments @('shell','ps','w')).Output
if ($Processes -match 'twrp install|/tmp/updater|update-binary') { throw 'Recovery is already installing a package. Stopping.' }
$Remote = '/tmp/' + $PackageName
[void](Device -Arguments @('push',$Package,$Remote))
$RemoteHash = (Device -Arguments @('shell','sha256sum',$Remote)).Output.Split(' ')[0]
if ($RemoteHash -ne $Record.sha256) { throw 'Remote ZIP hash mismatch.' }
Write-Output 'Installing the exact-baseline View patch in TWRP...'
$Result = Device -Arguments @('shell','twrp','install',$Remote) -AllowFailure
Write-Output $Result.Output
[void](Device -Arguments @('pull','/tmp/recovery.log',($Log + '.recovery.txt')) -AllowFailure)
$InstalledHash = (Device -Arguments @('shell','sha256sum','/system_root/system/framework/services.jar') -AllowFailure).Output.Split(' ')[0]
if ($Result.Code -ne 0 -or $InstalledHash -ne $Record.targetServicesSha256) { throw "Install could not be verified; phone remains in recovery. Inspect $Log" }
Write-Output "Verified services.jar: $InstalledHash"
[void](Device -Arguments @('reboot','system'))
Write-Output "Installation verified; Android is rebooting. Log: $Log"
