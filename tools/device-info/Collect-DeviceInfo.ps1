[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Root,
    [ValidatePattern('^[a-zA-Z0-9_.:-]+$')][string]$Serial,
    [ValidateRange(1,65535)][int]$AdbPort=5037,
    [switch]$ShellOnly,
    [switch]$NoZip,
    [switch]$NoPause
)
$ErrorActionPreference = 'Stop'
$CodeRoot = [IO.Path]::GetFullPath($Root)
. (Join-Path (Split-Path -Parent $PSScriptRoot) 'RuntimePaths.ps1')
$Root = Get-OtisTXRuntimeRoot $CodeRoot
. (Join-Path $PSScriptRoot 'FingerprintChecks.ps1')
. (Join-Path $PSScriptRoot 'ReleaseChecks.ps1')
$script:utf8 = New-Object System.Text.UTF8Encoding($false)
$script:records = New-Object 'System.Collections.Generic.List[object]'
$script:output = $null
$script:adb = $null
$script:deviceSerial = $null
$script:serverPort = $AdbPort
$script:package = 'com.pchanger.audit'
$script:installed = $false
$script:installAttempted = $false
$script:originalAbsent = $false
$script:appReports = New-Object 'System.Collections.Generic.List[object]'
$script:cleanupStatus = 'not-needed'
$script:probeStatus = 'not-started'
$script:exitCode = 0

function Write-Utf8([string]$Path, [string]$Content) {
    [System.IO.File]::WriteAllText($Path, $Content, $script:utf8)
}
function Write-Json([string]$Path, $Value) {
    Write-Utf8 $Path (ConvertTo-Json -InputObject $Value -Depth 40)
}
function Read-ReportText([string]$Name) {
    $path=Join-Path $script:output ('raw\'+$Name+'.txt')
    if (Test-Path -LiteralPath $path) { return [System.IO.File]::ReadAllText($path,$script:utf8) }
    return ''
}
function Native-Quote([string]$Value) {
    if ($Value -notmatch '[\s"]' -and $Value.Length -gt 0) { return $Value }
    $escaped = [regex]::Replace($Value, '(\\*)"', '$1$1\"')
    $escaped = [regex]::Replace($escaped, '(\\+)$', '$1$1')
    return '"' + $escaped + '"'
}
function Invoke-Adb([string[]]$Arguments, [int]$Timeout=30) {
    $start = [DateTime]::UtcNow
    $info = New-Object System.Diagnostics.ProcessStartInfo
    $info.FileName = $script:adb
    $effectiveArguments = @('-P',[string]$script:serverPort) + $Arguments
    $info.Arguments = (@($effectiveArguments | ForEach-Object { Native-Quote $_ }) -join ' ')
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $info.RedirectStandardOutput = $true
    $info.RedirectStandardError = $true
    $info.StandardOutputEncoding = $script:utf8
    $info.StandardErrorEncoding = $script:utf8
    $process = New-Object System.Diagnostics.Process
    $process.StartInfo = $info
    try {
        [void]$process.Start()
        $stdoutTask = $process.StandardOutput.ReadToEndAsync()
        $stderrTask = $process.StandardError.ReadToEndAsync()
        $timedOut = -not $process.WaitForExit($Timeout*1000)
        if ($timedOut) { $process.Kill(); $process.WaitForExit() }
        $stdout = $stdoutTask.GetAwaiter().GetResult()
        $stderr = $stderrTask.GetAwaiter().GetResult()
        return [pscustomobject]@{
            arguments=$Arguments; exitCode=$process.ExitCode; timedOut=$timedOut
            stdout=$stdout; stderr=$stderr
            elapsedSeconds=[Math]::Round(([DateTime]::UtcNow-$start).TotalSeconds,3)
        }
    } finally { $process.Dispose() }
}
function Save-Command([string]$Name, [string[]]$Arguments, [int]$Timeout=30) {
    $result = Invoke-Adb -Arguments $Arguments -Timeout $Timeout
    $file = Join-Path $script:output ('raw\'+$Name+'.txt')
    Write-Utf8 $file $result.stdout
    if ($result.stderr) { Write-Utf8 (Join-Path $script:output ('raw\'+$Name+'.stderr.txt')) $result.stderr }
    $script:records.Add([pscustomobject]@{
        name=$Name; arguments=$Arguments; adbServerPort=$script:serverPort; exitCode=$result.exitCode
        timedOut=$result.timedOut; elapsedSeconds=$result.elapsedSeconds
        outputFile=('raw/'+$Name+'.txt'); stderr=$result.stderr
    })
    return $result
}
function Shell-Capture([string]$Name,[string]$Command,[int]$Timeout=30) {
    return Save-Command -Name $Name -Arguments @('-s',$script:deviceSerial,'shell',$Command) -Timeout $Timeout
}
function Parse-Properties([string]$Text) {
    $result = [ordered]@{}
    foreach ($line in ($Text -split '\r?\n')) {
        if ($line -match '^\[([^\]]+)\]: \[(.*)\]$') { $result[$matches[1]]=$matches[2] }
    }
    return $result
}
function Html([object]$Value) { return [System.Net.WebUtility]::HtmlEncode([string]$Value) }
function Epoch-Vietnam($Value) {
    try { return [DateTimeOffset]::FromUnixTimeMilliseconds([long]$Value).ToOffset([TimeSpan]::FromHours(7)).ToString('yyyy-MM-dd HH:mm:ss.fff zzz') }
    catch { return $null }
}
function Luhn-Valid([string]$Value) {
    if ($Value -notmatch '^\d{15}$') { return $null }
    $sum=0
    for ($i=0;$i -lt 15;$i++) {
        $digit=[int]::Parse($Value.Substring($i,1))
        if ($i%2 -eq 1) { $digit*=2 }
        $sum += [int][Math]::Floor($digit/10) + $digit%10
    }
    return (($sum%10) -eq 0)
}
function Group-Bit([string]$Value) {
    try { if ($Value -notmatch '^[0-9a-fA-F]{2}(:[0-9a-fA-F]{2}){5}$') { return $null }; return ([Convert]::ToInt32($Value.Split(':')[0],16) -band 1) }
    catch { return $null }
}
function Run-Probe {
    $apk = Join-Path $PSScriptRoot 'Device-Research-Probe.apk'
    $manifest = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'probe-manifest.json') | ConvertFrom-Json
    if ((Get-FileHash -LiteralPath $apk -Algorithm SHA256).Hash.ToLowerInvariant() -ne $manifest.sha256) { throw 'Hash APK khong khop manifest. Khong cai app.' }
    $prior = Shell-Capture 'probe-package-before' ('pm path '+$script:package)
    if ($prior.exitCode -notin @(0,1) -or $prior.timedOut -or $prior.stderr.Trim()) { throw 'Khong xac minh duoc package truoc khi cai; bo qua probe de tranh ghi de.' }
    if ($prior.stdout.Trim()) {
        $script:probeStatus='skipped-existing-package'
        Write-Host 'App kiem tra da ton tai: giu nguyen, chi thu thap ADB.' -ForegroundColor Yellow
        return
    }
    $script:originalAbsent=$true
    $script:installAttempted=$true
    Write-Host '[App] Cai app chi doc du lieu...' -ForegroundColor Cyan
    $install=Save-Command 'probe-install' @('-s',$script:deviceSerial,'install','--no-incremental',$apk) 60
    if ($install.exitCode -ne 0 -or $install.stdout -notmatch '(?m)^Success\s*$') { throw 'Khong cai duoc app kiem tra. Xem raw/probe-install.' }
    $script:installed=$true
    foreach ($permission in @('READ_PHONE_STATE','ACCESS_FINE_LOCATION','ACTIVITY_RECOGNITION','BLUETOOTH_CONNECT')) {
        [void](Shell-Capture ('probe-grant-'+$permission) ('pm grant '+$script:package+' android.permission.'+$permission))
    }
    for ($attempt=1;$attempt -le 2;$attempt++) {
        if ($attempt -gt 1) { [void](Shell-Capture ('probe-stop-'+$attempt) ('am force-stop '+$script:package)) }
        $run=$script:runId+'-'+$attempt
        Write-Host ('[App] Lan doc '+$attempt+'/2, cho cam bien khoang 15 giay...') -ForegroundColor Cyan
        $launch=Shell-Capture ('probe-launch-'+$attempt) ('am start -W -n '+$script:package+'/.AuditActivity --es run '+$run) 40
        if ($launch.exitCode -ne 0 -or $launch.stdout -match '(?m)^Error:') { throw 'Khong mo duoc app kiem tra.' }
        $complete=$false
        $latest=$null
        $deadline=[DateTime]::UtcNow.AddSeconds(30)
        do {
            Start-Sleep -Seconds 2
            $read=Invoke-Adb @('-s',$script:deviceSerial,'shell','run-as',$script:package,'cat','files/audit.json') 10
            if ($read.exitCode -eq 0) {
                try {
                    $candidate=$read.stdout | ConvertFrom-Json
                    if ($candidate.run -eq $run) {
                        $latest=$candidate
                        if ($candidate.phase -eq 'complete') { $complete=$true }
                    }
                } catch { }
            }
        } while (-not $complete -and [DateTime]::UtcNow -lt $deadline)
        if ($null -eq $latest) { throw 'App khong tra JSON hop le; xem logcat cua probe.' }
        Write-Json (Join-Path $script:output ('app-'+$attempt+'.json')) $latest
        $script:appReports.Add($latest)
        if (-not $complete) { $script:probeStatus='partial-observation'; Write-Host 'Da co API, nhung chua ket thuc cua so quan sat cam bien.' -ForegroundColor Yellow }
    }
    if ($script:probeStatus -ne 'partial-observation') { $script:probeStatus='complete' }
    foreach ($name in @($script:package,'com.android.settings','com.android.vending')) {
        [void](Shell-Capture ('package-detail-'+$name) ('dumpsys package '+$name) 40)
    }
}
function Cleanup-Probe {
    if (-not $script:installAttempted -or -not $script:originalAbsent) { return }
    try {
        $present=Shell-Capture 'probe-package-cleanup-check' ('pm path '+$script:package)
        if (-not $present.stdout.Trim() -and $present.exitCode -in @(0,1) -and -not $present.timedOut -and -not $present.stderr.Trim()) {
            $script:cleanupStatus='already-absent'; return
        }
        $remove=Save-Command 'probe-uninstall' @('-s',$script:deviceSerial,'uninstall',$script:package) 40
        $check=Shell-Capture 'probe-package-after-cleanup' ('pm path '+$script:package)
        if ($remove.exitCode -eq 0 -and $remove.stdout -match 'Success' -and -not $check.stdout.Trim() -and $check.exitCode -in @(0,1) -and -not $check.timedOut -and -not $check.stderr.Trim()) {
            $script:cleanupStatus='removed'; $script:installed=$false
        } else { $script:cleanupStatus='failed'; $script:exitCode=2 }
    } catch { $script:cleanupStatus='failed'; $script:exitCode=2; Write-Host ('Khong go duoc app: '+$_.Exception.Message) -ForegroundColor Yellow }
}
function Finish-Report {
    if (-not $script:output) { return }
    $properties=Parse-Properties (Read-ReportText 'getprop-before')
    $app=$null
    if ($script:appReports.Count -gt 0) { $app=$script:appReports[$script:appReports.Count-1] }
    $gaps=@($script:records | Where-Object { $_.exitCode -ne 0 -or $_.timedOut })
    $findings=New-Object 'System.Collections.Generic.List[object]'
    $expectedHash=$null
    $expectedPath=Join-Path $PSScriptRoot 'expected-build.json'
    if (Test-Path -LiteralPath $expectedPath) {
        try {
            $expected=Get-Content -LiteralPath $expectedPath -Raw -Encoding UTF8 | ConvertFrom-Json
            $expectedHash=$expected.extendedFrameworkSha256
            Write-Json (Join-Path $script:output 'expected-build.json') $expected
        } catch { $expectedHash=$null }
    }
    $hashOutput=Get-Content -LiteralPath (Join-Path $script:output 'raw\framework-hashes.txt') -Raw -ErrorAction SilentlyContinue
    $frameworkComparison=Get-FrameworkComparison ([string]$hashOutput) ([string]$expectedHash)
    $romComparison=Get-RomComparison ((Read-ReportText 'framework-hashes')+"`n"+(Read-ReportText 'native-hashes')) $expected
    $bootAssessment=Get-BootAssessment $properties (Parse-Properties (Read-ReportText 'getprop-after')) ((Read-ReportText 'boot-crashes-before')+"`n"+(Read-ReportText 'boot-crashes-after')) (Read-ReportText 'system-server-before') (Read-ReportText 'system-server-after')
    $profileComparison=Get-ProfileComparison (Read-ReportText 'pchanger-profile') (Read-ReportText 'pchanger-protected-profile') (Read-ReportText 'profile-after') (Read-ReportText 'protected-profile-after')
    $extendedVerification=@(Get-ExtendedVerification $app)
    $coverage=@(Get-FingerprintCoverage $app)
    if ($romComparison.status -eq 'different') { $findings.Add([pscustomobject]@{code='ROM_COMPONENTS_DIFFERENT';severity='review';detail='Mot hoac nhieu thanh phan ROM khac bo Extended di kem. Xem romComparison.components de biet file nao.'}) }
    if ($bootAssessment.kernelUidCrashSignatureObserved) { $findings.Add([pscustomobject]@{code='KERNEL_UID_CRASH_SIGNATURE';severity='review';detail='Log crash co StackOverflowError va PchangerKernel.invoke. Doi chieu thoi gian log, trang thai boot va hash framework; log co the tu lan loi truoc.'}) }
    if ($bootAssessment.systemServerRestartObserved) { $findings.Add([pscustomobject]@{code='SYSTEM_SERVER_RESTART_OBSERVED';severity='review';detail='PID system_server thay doi trong lan thu thap.'}) }
    if ($profileComparison.copyStatus -eq 'different') { $findings.Add([pscustomobject]@{code='PROFILE_COPIES_DIFFERENT';severity='review';detail='Hai ban ho so /system/Utils va /system/etc khac nhau.'}) }
    if ($profileComparison.changedDuringCollection -eq $true) { $findings.Add([pscustomobject]@{code='PROFILE_CHANGED_DURING_COLLECTION';severity='review';detail='Ho so thay doi trong lan thu thap; cac mau co the thuoc cac lan Change khac nhau.'}) }
    if ($profileComparison.primarySchema -eq 'unsupported-schema' -or $profileComparison.protectedSchema -eq 'unsupported-schema') { $findings.Add([pscustomobject]@{code='PROFILE_SCHEMA_UNSUPPORTED';severity='review';detail='Ho so doc duoc co schema khac 1.'}) }
    foreach ($check in @($extendedVerification | Where-Object status -eq 'different')) { $findings.Add([pscustomobject]@{code='EXTENDED_VALUE_DIFFERENT';severity='review';detail=($check.area+': app khac gia tri ho so; xem extendedVerification.')}) }
    if ($frameworkComparison.status -eq 'different') {
        $findings.Add([pscustomobject]@{code='FRAMEWORK_BUILD_DIFFERENT';severity='review';detail='Framework tren may khac snapshot build di kem collector. Khong ap ket qua ban build nay cho framework dang cai.'})
    }
    if ($null -ne $app) {
        foreach ($finding in @(Get-FingerprintFindings $app)) { $findings.Add($finding) }
        if ($app.gpu -isnot [string] -and $app.gpu.GL10_vendor -ne $app.gpu.GLES20_vendor) { $findings.Add([pscustomobject]@{code='GPU_VENDOR_MISMATCH';detail='GL10 va GLES20 tra vendor khac nhau trong cung app/EGL context.'}) }
        if ((Group-Bit $app.wifi.mac) -eq 1) { $findings.Add([pscustomobject]@{code='WIFI_MAC_GROUP_BIT';detail='MAC getter co bit group/multicast bat.'}) }
        if ((Group-Bit $app.wifi.bssid) -eq 1) { $findings.Add([pscustomobject]@{code='BSSID_GROUP_BIT';detail='BSSID getter co bit group/multicast bat.'}) }
        $before=$app.syntheticLocation.rawParcelBeforeGetters
        $after=$app.syntheticLocation.rawParcel
        if ($null -ne $before.latitude -and $null -ne $after.latitude -and ($before.latitude -ne $after.latitude -or $before.longitude -ne $after.longitude)) { $findings.Add([pscustomobject]@{code='LOCATION_PARCEL_ORDER';detail='Toa do payload Parcel thay doi sau khi goi getter tren cung Location thu nghiem.'}) }
        if ($app.extendedProfile -is [string] -and $app.extendedProfile -match 'ENOENT|No such file') { $findings.Add([pscustomobject]@{code='EXTENDED_PROFILE_MISSING';detail='Khong co PchangerExtra.properties o trang thai thu thap.'}) }
    }
    $normalized=[ordered]@{
        schemaVersion=3; runId=$script:runId; serialAtCollection=$script:deviceSerial
        capturedVietnam=$script:capturedVietnam; adbServerPort=$script:serverPort; probeStatus=$script:probeStatus
        cleanupStatus=$script:cleanupStatus; appSamples=$script:appReports.Count
        properties=$properties; app=$app; findings=@($findings.ToArray())
        frameworkComparison=$frameworkComparison
        romComparison=$romComparison;bootAssessment=$bootAssessment
        profileComparison=$profileComparison;extendedVerification=$extendedVerification
        coverage=$coverage
        imeiLuhnValid=if ($app) { Luhn-Valid ([string]$app.telephony.getImei) } else { $null }
        wifiMacGroupBit=if ($app) { Group-Bit ([string]$app.wifi.mac) } else { $null }
        bssidGroupBit=if ($app) { Group-Bit ([string]$app.wifi.bssid) } else { $null }
        probeApkSha256=if (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'Device-Research-Probe.apk')) { (Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'Device-Research-Probe.apk')).Hash.ToLowerInvariant() } else { $null }
        scope='ADB shell + ordinary application UID; no root elevation, reboot, profile changes or new location requests.'
    }
    Write-Json (Join-Path $script:output 'COMPARISON.json') $normalized
    Write-Json (Join-Path $script:output 'command-index.json') @($script:records.ToArray())
    $metadata=[ordered]@{schemaVersion=2;reportSchemaVersion=3;runId=$script:runId;serial=$script:deviceSerial;capturedVietnam=$script:capturedVietnam;adb=$script:adb;adbServerPort=$script:serverPort;probeStatus=$script:probeStatus;cleanupStatus=$script:cleanupStatus;commandCount=$script:records.Count;commandsWithErrors=$gaps.Count;appSamples=$script:appReports.Count;fatalError=$script:fatalError}
    Write-Json (Join-Path $script:output 'metadata.json') $metadata
    $lines=New-Object 'System.Collections.Generic.List[string]'
    $lines.Add('# Bao cao thong tin may Android')
    $lines.Add('')
    $lines.Add('Thoi gian Viet Nam: '+$script:capturedVietnam)
    $lines.Add('Serial khi thu: '+$script:deviceSerial)
    $lines.Add('App probe: '+$script:probeStatus+'; so mau: '+$script:appReports.Count+'; don app: '+$script:cleanupStatus)
    $lines.Add('So lenh: '+$script:records.Count+'; lenh co loi/khong du quyen: '+$gaps.Count)
    $lines.Add('')
    $lines.Add('## Gia tri ung dung nhan duoc')
    $lines.Add('')
    $lines.Add('| Truong | Gia tri |')
    $lines.Add('|---|---|')
    $rows=[ordered]@{
        'Boot status'=$bootAssessment.status
        'ROM 7 components vs bundled build'=$romComparison.status
        'Profile copies'=$profileComparison.copyStatus
        'Profile revision (primary)'=$profileComparison.primaryRevision
        'Framework vs bundled build'=$frameworkComparison.status
        'Framework SHA-256 (device)'=$frameworkComparison.actualSha256
        'Framework SHA-256 (expected)'=$frameworkComparison.expectedSha256
        Model=if ($app) {$app.build.MODEL} else {$properties['ro.product.model']}
        Brand=if ($app) {$app.build.BRAND} else {$properties['ro.product.brand']}
        Manufacturer=if ($app) {$app.build.MANUFACTURER} else {$properties['ro.product.manufacturer']}
        Board=if ($app) {$app.build.BOARD} else {$properties['ro.product.board']}
        Hardware=if ($app) {$app.build.HARDWARE} else {$properties['ro.hardware']}
        Fingerprint=if ($app) {$app.build.FINGERPRINT} else {$properties['ro.build.fingerprint']}
        Android=if ($app) {$app.build.RELEASE} else {$properties['ro.build.version.release']}
        SDK=if ($app) {$app.build.SDK_INT} else {$properties['ro.build.version.sdk']}
    }
    if ($app) {
        $rows['Android ID (app)']=$app.androidId
        $rows['GL10 vendor']=$app.gpu.GL10_vendor; $rows['GL10 renderer']=$app.gpu.GL10_renderer
        $rows['GLES20 vendor']=$app.gpu.GLES20_vendor; $rows['GLES20 renderer']=$app.gpu.GLES20_renderer
        $rows['IMEI']=$app.telephony.getImei; $rows['IMEI checksum Luhn']=$normalized.imeiLuhnValid
        $rows['SIM operator']=$app.telephony.getSimOperator; $rows['SIM state']=$app.telephony.getSimState
        $rows['Wi-Fi MAC']=$app.wifi.mac; $rows['BSSID']=$app.wifi.bssid; $rows['SSID']=$app.wifi.ssid
        $rows['Latitude (getter)']=$app.syntheticLocation.getters.latitude; $rows['Longitude (getter)']=$app.syntheticLocation.getters.longitude
        $rows['Sensors']=$app.sensors.Count
        $rows['RAM total bytes (app)']=$app.memory.totalBytes
        $rows['Kernel release (app uname)']=$app.runtime.uname.release
        $rows['Kernel release (Java os.version)']=$app.runtime.osVersion
        $rows['Uptime (Java /proc read)']=$app.runtime.procUptime
        $rows['SystemClock elapsedRealtime (unchanged API)']=$app.runtime.elapsedRealtimeMillis
        $rows['UID (Os.getuid)']=$app.runtime.osGetuid
        $rows['Profile source (app)']=$app.extendedProfileSource
        $rows['Profile schema valid (app)']=$app.extendedProfileSchemaValid
        $rows['Data total bytes (app)']=$app.storage.totalBytes
        $rows['App firstInstallTime (Vietnam)']=Epoch-Vietnam $app.packages.'com.pchanger.audit'.firstInstallTime
    }
    foreach ($entry in $rows.GetEnumerator()) { $lines.Add('| '+$entry.Key+' | '+([string]$entry.Value).Replace('|','\|').Replace("`r",' ').Replace("`n",' ')+' |') }
    $lines.Add('');$lines.Add('## Thanh phan ROM');$lines.Add('')
    foreach ($item in $romComparison.components) { $lines.Add('- '+$item.path+': '+$item.status+'; SHA-256 doc duoc: '+$item.actualSha256) }
    $lines.Add('');$lines.Add('## Ho so Extended so voi API app');$lines.Add('')
    foreach ($item in $extendedVerification) { $lines.Add('- '+$item.area+': '+$item.status+'; ho so = '+([string]$item.expected)+'; app = '+([string]$item.observed)) }
    if ($extendedVerification.Count -eq 0) { $lines.Add('Chua co app sample/ho so hop le hoac cac tinh nang chua bat. Khong ket luan da ap dung.') }
    $lines.Add('');$lines.Add('## Diem can doi chieu');$lines.Add('')
    foreach ($finding in $findings) { $lines.Add('- '+$finding.code+': '+$finding.detail) }
    if ($findings.Count -eq 0) { $lines.Add('Khong phat hien mau thuan trong cac phep kiem tu dong da chay; khong dong nghia moi thong tin deu that hoac deu fake.') }
    $lines.Add('');$lines.Add('## Pham vi da co bang chung API app');$lines.Add('')
    foreach ($item in $coverage) { $lines.Add('- '+$item.area+': '+$item.status+'; '+$item.source) }
    $lines.Add('');$lines.Add('## Gioi han va du lieu goc');$lines.Add('')
    $lines.Add('Thu thap du lieu doc duoc duoi quyen ADB shell va app thong thuong. Muc bi chan quyen, khong ton tai hoac het timeout duoc ghi trong command-index.json; khong coi la gia tri 0.')
    $lines.Add('GPS la Location tu tao de kiem tra getter/Parcel, khong phai vi tri thuc hay GPS fix. Payload raw chi giai theo layout API 32 da xac minh; Android khac van co getter, Parcel copy va byteCount.')
    $lines.Add('Cac finding severity=review chi ra khac biet can doi chieu, khong ket luan ung dung dich da phat hien may. Moc PHB110: https://www.oneplus.com/cn/11/specs ; kich thuoc hien thi co the bi override, camera co the bi HAL/binning gioi han.')
    $lines.Add('Framework comparison: match = file trung snapshot build di kem; different = khac; unverified = thieu hash hop le. Khong thay the kiem tra boot/API tren may. Timestamp trung giua package can doi chieu restore/cai dong loat/override; khong tu la loi hay bang chung phat hien.')
    $lines.Add('ROM comparison doi chieu du 7 thanh phan. Log crash gioi han 500 dong moi nhat moi lan; dau vet loi co the la lich su. Boot chua xong/TWRP thi bo qua app; khong cho vo han. Hai lan PID khac nhau la bang chung system_server da khoi dong lai, chua tu xac dinh nguyen nhan.')
    $lines.Add('Kernel/uptime duoc do rieng qua Java/libcore va ADB shell. SystemClock, native syscall va /proc doc qua shell co the giu gia tri that. releaseOnly=true khong override kernel build version. Display realSize la kich thuoc logic co the override, khong phai panel vat ly. Sensor khong co event thi chua xac minh duoc step.')
    $lines.Add('Android ID khac shell/app co the la hanh vi binh thuong theo khoa ky. App bi chan IMEI/serial/SSID duoc ghi ERROR thay vi ket luan fake hong.')
    $lines.Add('Khong doc tin nhan, mat khau, token, du lieu rieng cua ung dung; khong tao bugreport toan bo. Report co the chua IMEI, IMSI, so dien thoai, SSID va ho so fake; tat ca luu cuc bo.')
    $lines.Add('COMPARISON.json la ban chuan hoa cho doi chieu; app-1.json/app-2.json va raw/ la bang chung. command-index.json luu lenh, exit code va timeout. file-hashes.json luu SHA-256 cac tep thu duoc.')
    $lines.Add('Khong tu reboot, flash, sua ho so, bat Wi-Fi/GPS hoac nang quyen root. App tam va quyen rieng cua no duoc go sau thu thap; cai app se tao ban ghi cai dat tam.')
    if ($script:cleanupStatus -eq 'failed') { $lines.Add('CAN XU LY: app tam chua go duoc. Ket noi lai may va chay: adb -s '+$script:deviceSerial+' uninstall '+$script:package) }
    if ($script:fatalError) { $lines.Add('LOI: '+$script:fatalError) }
    Write-Utf8 (Join-Path $script:output 'BAO-CAO.md') ($lines -join "`r`n")
    $htmlRows=(@($rows.GetEnumerator() | ForEach-Object { '<tr><th>'+(Html $_.Key)+'</th><td>'+(Html $_.Value)+'</td></tr>' }) -join '')
    $findingHtml=(@($findings | ForEach-Object { '<li><b>'+(Html $_.code)+'</b>: '+(Html $_.detail)+'</li>' }) -join '')
    $page='<!doctype html><html lang="vi"><meta charset="utf-8"><title>Device Research Report</title><style>body{font:15px system-ui;margin:32px auto;max-width:1050px;padding:0 18px;color:#17212b}table{width:100%;border-collapse:collapse}th,td{padding:9px;text-align:left;border-bottom:1px solid #ddd;word-break:break-word}th{width:27%;background:#f4f6f8}pre{white-space:pre-wrap;background:#f4f6f8;padding:18px}h1{font-size:25px}</style><h1>Bao cao thong tin may Android</h1><p>'+ (Html $script:capturedVietnam)+' | Serial: '+(Html $script:deviceSerial)+'</p><p>App probe: '+(Html $script:probeStatus)+' | Don app: '+(Html $script:cleanupStatus)+'</p><table>'+$htmlRows+'</table><h2>Diem can doi chieu</h2><ul>'+$findingHtml+'</ul><h2>Chi tiet va gioi han</h2><pre>'+(Html ($lines -join "`n"))+'</pre></html>'
    Write-Utf8 (Join-Path $script:output 'BAO-CAO.html') $page
    $hashes=@(Get-ChildItem -LiteralPath $script:output -Recurse -File | ForEach-Object { [pscustomobject]@{file=$_.FullName.Substring($script:output.Length+1).Replace('\','/');bytes=$_.Length;sha256=(Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant()} })
    Write-Json (Join-Path $script:output 'file-hashes.json') $hashes
    if (-not $NoZip) {
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [System.IO.Compression.ZipFile]::CreateFromDirectory($script:output,$script:output+'.zip',[System.IO.Compression.CompressionLevel]::Optimal,$true)
    }
    Write-Host ('BAO CAO: '+$script:output) -ForegroundColor Green
    if (-not $NoZip) { Write-Host ('FILE ZIP: '+$script:output+'.zip') -ForegroundColor Green }
}

try {
    $Root=[System.IO.Path]::GetFullPath($Root)
    foreach ($candidate in @((Join-Path $Root 'data\adb\adb.exe'),(Join-Path $PSScriptRoot 'adb.exe'))) {
        if (Test-Path -LiteralPath $candidate) { $script:adb=$candidate;break }
    }
    if (-not $script:adb) { $command=Get-Command adb.exe -ErrorAction SilentlyContinue;if ($command) {$script:adb=$command.Source} }
    if (-not $script:adb) { throw 'Khong tim thay ADB. Giu BAT trong thu muc OtisTX changer co data/adb/adb.exe.' }
    Write-Host 'DEVICE RESEARCH - Thu thap thong tin Android' -ForegroundColor Cyan
    $devices=Invoke-Adb @('devices','-l')
    if ($devices.exitCode -ne 0 -or $devices.timedOut) { throw ('Khong doc duoc danh sach ADB: '+$devices.stderr) }
    $ready=@($devices.stdout -split '\r?\n' | Where-Object { $_ -match '^\S+\s+(?:device|recovery)(?:\s|$)' } | ForEach-Object { ($_ -split '\s+')[0] })
    # Reuse xViewer's separate ADB server only when it is already listening.
    if ($ready.Count -eq 0 -and -not $PSBoundParameters.ContainsKey('AdbPort')) {
        $listener=$null
        if (Get-Command Get-NetTCPConnection -ErrorAction SilentlyContinue) { $listener=Get-NetTCPConnection -LocalPort 5038 -State Listen -ErrorAction SilentlyContinue }
        if ($listener) {
            $script:serverPort=5038
            $other=Invoke-Adb @('devices','-l')
            $otherReady=@($other.stdout -split '\r?\n' | Where-Object { $_ -match '^\S+\s+(?:device|recovery)(?:\s|$)' } | ForEach-Object { ($_ -split '\s+')[0] })
            if ($other.exitCode -eq 0 -and $otherReady.Count -gt 0) { $devices=$other;$ready=$otherReady;Write-Host 'Dung ADB server dang chay o cong 5038.' }
            else { $script:serverPort=5037 }
        }
    }
    if ($Serial) { if ($Serial -notin $ready) { throw 'Serial da chon chua san sang. Kiem tra cap USB va cho phep USB debugging.' };$script:deviceSerial=$Serial }
    elseif ($ready.Count -eq 1) { $script:deviceSerial=$ready[0] }
    elseif ($ready.Count -gt 1) {
        Write-Host 'Co nhieu may. Chon dung may can thu thap:'
        for ($i=0;$i -lt $ready.Count;$i++) { Write-Host (($i+1).ToString()+'. '+$ready[$i]) }
        $choice=Read-Host 'Nhap so thu tu'
        $number=0
        if (-not [int]::TryParse($choice,[ref]$number) -or $number -lt 1 -or $number -gt $ready.Count) { throw 'Lua chon khong hop le.' }
        $script:deviceSerial=$ready[$number-1]
    } else { Write-Host $devices.stdout;throw 'Chua co may Android san sang. Mo khoa may, cam USB, bat USB debugging va chap nhan quyen ADB.' }
    if ($script:deviceSerial -notmatch '^[a-zA-Z0-9_.:-]+$') { throw 'Serial khong hop le.' }
    $zone=[TimeZoneInfo]::FindSystemTimeZoneById('SE Asia Standard Time')
    $now=[TimeZoneInfo]::ConvertTimeFromUtc([DateTime]::UtcNow,$zone)
    $script:capturedVietnam=$now.ToString('yyyy-MM-dd HH:mm:ss')+' UTC+7'
    $script:runId='research-'+$now.ToString('yyyyMMdd-HHmmss')+'-'+[Guid]::NewGuid().ToString('N').Substring(0,6)
    $safeSerial=$script:deviceSerial.Replace(':','_')
    $script:output=Join-Path $Root ('BaoCao-May\'+$now.ToString('yyyyMMdd-HHmmss')+'-'+$safeSerial+'-'+$script:runId.Substring($script:runId.Length-6))
    [void][System.IO.Directory]::CreateDirectory((Join-Path $script:output 'raw'))
    Write-Utf8 (Join-Path $script:output 'raw\adb-devices.txt') $devices.stdout
    [void](Save-Command 'adb-version' @('version'))
    $initial=Shell-Capture 'getprop-before' 'getprop' 10
    $initialProps=Parse-Properties $initial.stdout
    $bootReady=[string]$initialProps['sys.boot_completed'] -eq '1' -and [string]$initialProps['ro.twrp.version'] -eq '' -and [string]$initialProps['ro.bootmode'] -notmatch '^(recovery|twrp)$'
    [void](Shell-Capture 'system-server-before' 'pidof system_server' 5)
    [void](Shell-Capture 'boot-crashes-before' 'logcat -b crash -d -v threadtime -t 500' 10)
    if (-not $bootReady) { Write-Host 'Android chua boot xong/TWRP: thu log va file doc duoc; bo qua lenh dich vu va cai app.' -ForegroundColor Yellow }
    $commands=@(
        @('device-clock','date; date +%s; cat /proc/uptime; cat /proc/sys/kernel/random/boot_id'),
        @('shell-identity','id; getenforce; uname -a'),
        @('cpuinfo','cat /proc/cpuinfo'),
        @('memory','cat /proc/meminfo'),
        @('kernel','cat /proc/version; cat /proc/cmdline'),
        @('storage','df -h; cat /proc/mounts; cat /proc/partitions'),
        @('network-interfaces','ip addr; ip route; cat /proc/net/dev; ls -l /sys/class/net'),
        @('hardware-sysfs','ls -l /sys/class/kgsl /sys/class/misc/mali0 /sys/devices/platform/18500000.mali; cat /sys/class/kgsl/kgsl-3d0/gpu_model; cat /sys/devices/platform/18500000.mali/gpuinfo'),
        @('build-system','cat /system/build.prop'),
        @('build-vendor','cat /vendor/build.prop'),
        @('build-product','cat /product/build.prop'),
        @('build-system-ext','cat /system_ext/etc/build.prop'),
        @('build-odm','cat /odm/etc/build.prop'),
        @('pchanger-files','ls -laZ /system/Utils; sha256sum /system/Utils/*'),
        @('pchanger-profile','cat /system/Utils/PchangerExtra.properties'),
        @('pchanger-protected-profile','cat /system/etc/PchangerExtra.properties'),
        @('pchanger-selected-identity','cat /system/etc/PchangerIdentity.properties'),
        @('pchanger-values','for f in /system/Utils/*; do [ -f "$f" ] || continue; echo "FILE $f"; cat "$f"; echo; done'),
        @('xrom-profile','ls -lZ /data/system/xgrok.txt; cat /data/system/xgrok.txt'),
        @('framework-hashes','sha256sum /system/framework/framework.jar /system/framework/framework-location.jar /system/framework/services.jar /apex/com.android.wifi/javalib/framework-wifi.jar'),
        @('native-hashes','sha256sum /system/lib/libandroid_runtime.so /system/lib/libpchanger_rt.so /system/lib64/libpchanger_jni.so /system/lib64/libpchanger_rt.so /system/lib64/libGLESv2.so /system/lib64/libandroid_runtime.so /system/lib64/bootstrap/libc.so /system/bin/xgrok'),
        @('boot-processes','ps -A')
    )
    foreach ($item in $commands) { Write-Host ('[ADB] '+$item[0]);[void](Shell-Capture $item[0] $item[1] 10) }
    if ($bootReady) {
        foreach ($item in @(
            @('android-id-shell','settings get secure android_id'),@('settings-system','settings list system'),
            @('settings-secure','settings list secure'),@('settings-global','settings list global'),
            @('display-size','wm size; wm density'),@('system-features','pm list features'),
            @('packages','pm list packages -f -U'),@('services','dumpsys -l'),
            @('setup-state','settings get secure user_setup_complete; settings get global device_provisioned')
        )) { [void](Shell-Capture $item[0] $item[1] 15) }
    foreach ($service in @('display','SurfaceFlinger','sensorservice','battery','wifi','bluetooth_manager','telephony.registry','location','media.camera','media.drm','connectivity','activity','window')) {
        Write-Host ('[ADB] dumpsys '+$service)
        [void](Shell-Capture ('dumpsys-'+$service) ('dumpsys '+$service) 15)
    }
    }
    if ($ShellOnly) { $script:probeStatus='shell-only-requested' }
    elseif (-not $bootReady) { $script:probeStatus='skipped-boot-incomplete';$script:exitCode=2 }
    else {
        try { Run-Probe }
        catch { $script:probeStatus='failed';Write-Utf8 (Join-Path $script:output 'probe-error.txt') $_.Exception.ToString();Write-Host ('Probe: '+$_.Exception.Message) -ForegroundColor Yellow;$script:exitCode=2 }
        finally {
            [void](Shell-Capture 'probe-logcat' 'logcat -d -v threadtime -t 500 -s PCFakeAudit:I AndroidRuntime:E "*:S"' 10)
            Cleanup-Probe
        }
    }
    [void](Shell-Capture 'getprop-after' 'getprop' 10)
    [void](Shell-Capture 'system-server-after' 'pidof system_server' 5)
    [void](Shell-Capture 'boot-crashes-after' 'logcat -b crash -d -v threadtime -t 500' 10)
    [void](Shell-Capture 'boot-logcat' 'logcat -b main -b system -d -v threadtime -t 500' 10)
    [void](Shell-Capture 'profile-after' 'cat /system/Utils/PchangerExtra.properties' 10)
    [void](Shell-Capture 'protected-profile-after' 'cat /system/etc/PchangerExtra.properties' 10)
    [void](Shell-Capture 'selected-identity-after' 'cat /system/etc/PchangerIdentity.properties' 10)
} catch {
    $script:fatalError=$_.Exception.Message
    $script:exitCode=1
    Write-Host ('LOI: '+$script:fatalError) -ForegroundColor Red
    Cleanup-Probe
} finally {
    try { Finish-Report } catch { $script:exitCode=1;Write-Host ('Loi ghi bao cao: '+$_.Exception.Message) -ForegroundColor Red }
    if (-not $NoPause) { [void](Read-Host 'Nhan Enter de dong cua so') }
}
exit $script:exitCode
