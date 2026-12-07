# Pure checks over collected app data. Does not contact or modify a device.
function Get-FingerprintFindings($App) {
    if ($null -eq $App) { return }
    if ($App.gpu -isnot [string] -and
        [string]$App.gpu.GLES20_renderer -match 'Adreno' -and
        [string]$App.gpu.GLES20_extensions -match '\bGL_ARM_mali_(shader|program)_binary\b') {
        [pscustomobject]@{code='GPU_PROFILE_CAPABILITY_DIFFERENCE';severity='review';detail='Renderer bao Adreno nhung extensions co Mali binary. Ten GPU khong mo phong driver/capabilities.'}
    }
    if ([string]$App.build.MODEL -eq 'PHB110') {
        $width=0; $height=0
        $hasWidth=[int]::TryParse([string]$App.display.realWidth,[ref]$width)
        $hasHeight=[int]::TryParse([string]$App.display.realHeight,[ref]$height)
        if ($hasWidth -and $hasHeight -and $width -gt 0 -and $height -gt 0 -and
            -not (($width -eq 1440 -and $height -eq 3216) -or ($width -eq 3216 -and $height -eq 1440))) {
            [pscustomobject]@{code='PHB110_DISPLAY_DIFFERENCE';severity='review';detail="Real display ${width}x${height} khac moc tham chieu OnePlus 11 1440x3216; can xet override do phan giai/ROM."}
        }
        foreach ($camera in @($App.cameras)) {
            if ([string]$camera.LENS_FACING -eq '1' -and
                [string]$camera.SENSOR_INFO_PIXEL_ARRAY_SIZE -eq '4032x3024') {
                [pscustomobject]@{code='PHB110_CAMERA_DIFFERENCE';severity='review';detail='Camera sau cong bo pixel array 4032x3024 (~12 MP), khac moc camera chinh 50 MP. Can xet HAL/binning; chua ket luan phan cung chi tu truong nay.'}
                break
            }
        }
    }
    if ([string]$App.telephony.getSimState -eq '1' -and
        [string]$App.telephony.getSimOperator -match '^\d{5,6}$') {
        [pscustomobject]@{code='SIM_OPERATOR_WHILE_ABSENT';severity='review';detail='SIM state ABSENT nhung van co SIM operator. Kiem tra override va du lieu luu dem; khong tu coi operator luu dem la loi.'}
    }
    if ([string]$App.build.MODEL -eq 'PHB110' -and
        $App.hardware -isnot [string] -and [string]$App.hardware.cpuInfo -match '(?i)exynos\s*9810') {
        [pscustomobject]@{code='PHB110_CPU_DIFFERENCE';severity='review';detail='App doc duoc Exynos 9810 tu /proc/cpuinfo trong khi model la PHB110. Build/property khong thay CPU that.'}
    }
    if ($App.packages -and $App.packages -isnot [string]) {
        $pairs=@{}
        foreach ($entry in $App.packages.PSObject.Properties) {
            $first=0L; $last=0L; $wall=0L
            if (-not [long]::TryParse([string]$entry.Value.firstInstallTime,[ref]$first) -or
                -not [long]::TryParse([string]$entry.Value.lastUpdateTime,[ref]$last)) { continue }
            $hasWall=[long]::TryParse([string]$App.wallMillis,[ref]$wall) -and $wall -gt 0
            if ($first -le 0 -or $last -lt $first -or ($hasWall -and $last -gt $wall)) {
                [pscustomobject]@{code='PACKAGE_TIME_INVALID';severity='review';detail="Package $($entry.Name) co timestamp <= 0, update truoc install hoac sau thoi diem lay mau."}
                continue
            }
            $key="$first/$last"
            if (-not $pairs.ContainsKey($key)) { $pairs[$key]=@() }
            $pairs[$key]+=$entry.Name
        }
        foreach ($key in @($pairs.Keys | Sort-Object)) {
            if ($pairs[$key].Count -gt 1) {
                [pscustomobject]@{code='PACKAGE_TIMESTAMPS_SHARED';severity='review';detail=('Nhieu package cung cap timestamp '+$key+': '+($pairs[$key] -join ', ')+'. Co the do restore/cai dong loat hoac override chung; khong tu ket luan bi phat hien.')}
            }
        }
    }
}

# Parse only the exact framework.jar row: services.jar and permission errors are
# not evidence of the installed framework version. Unknown is never a pass.
function Get-FrameworkComparison([string]$HashOutput,[string]$ExpectedSha256) {
    $actual=$null
    foreach ($line in ($HashOutput -split '\r?\n')) {
        if ($line -match '^\s*([0-9a-fA-F]{64})\s+\*?/system/framework/framework\.jar\s*$') {
            $candidate=$Matches[1].ToLowerInvariant()
            if ($actual -and $actual -ne $candidate) {
                return [pscustomobject]@{status='unverified';actualSha256=$null;expectedSha256=$ExpectedSha256;detail='Conflicting framework hash rows.'}
            }
            $actual=$candidate
        }
    }
    $expected=if ($ExpectedSha256 -match '^[0-9a-fA-F]{64}$') { $ExpectedSha256.ToLowerInvariant() } else { $null }
    $status=if (-not $actual -or -not $expected) { 'unverified' } elseif ($actual -eq $expected) { 'match' } else { 'different' }
    [pscustomobject]@{status=$status;actualSha256=$actual;expectedSha256=$expected;detail='So voi snapshot build di kem collector; match chi xac nhan file, khong xac nhan boot/hook/Shopee.'}
}

function Get-FingerprintCoverage($App) {
    foreach ($field in @('memory','storage')) {
        $bytes=0L
        $observed=$null -ne $App -and [long]::TryParse([string]$App.$field.totalBytes,[ref]$bytes) -and $bytes -gt 0
        [pscustomobject]@{area=$field;status=if($observed){'observed'}else{'unverified'};source='ordinary application UID; totalBytes'}
    }
    $cpu=[string]$App.hardware.cpuInfo
    [pscustomobject]@{area='cpu';status=if($cpu -and $cpu -notmatch '^ERROR '){'observed'}else{'unverified'};source='ordinary application UID; /proc/cpuinfo'}
    foreach ($type in @(5,8)) {
        $events=@($App.environmentSensorEvents | Where-Object { [string]$_.type -eq [string]$type })
        [pscustomobject]@{area="sensor$type";status=if($events.Count -gt 0){'observed'}else{'unverified'};source='real sensor events in observation window; no events does not prove missing hardware'}
    }
    foreach ($area in @('wifiScanCellLocationConsistency','shopeeRuntime')) {
        [pscustomobject]@{area=$area;status='unverified';source='Not established by this independent probe'}
    }
}
