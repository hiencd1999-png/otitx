# Pure checks over saved evidence. Missing observations never count as a pass.
function Get-RomComparison([string]$HashOutput,$Expected) {
    $components=@(foreach ($item in @($Expected.components)) {
        if (-not $item.path) { continue }
        $values=@(@(foreach ($line in ($HashOutput -split '\r?\n')) {
            if ($line -match '^\s*([0-9a-fA-F]{64})\s+\*?(/\S+)\s*$' -and $Matches[2] -ceq $item.path) { $Matches[1].ToLowerInvariant() }
        }) | Sort-Object -Unique)
        $expectedHash=if ([string]$item.sha256 -match '^[0-9a-fA-F]{64}$') { $item.sha256.ToLowerInvariant() } else { $null }
        $actual=if ($values.Count -eq 1) { $values[0] } else { $null }
        [pscustomobject]@{path=$item.path;expectedSha256=$expectedHash;actualSha256=$actual;status=if (-not $actual -or -not $expectedHash) {'unverified'} elseif ($actual -eq $expectedHash) {'match'} else {'different'}}
    })
    $status=if (@($components | Where-Object status -eq 'different').Count) {'different'} elseif ($components.Count -ne 7 -or @($components.path | Sort-Object -Unique).Count -ne 7 -or @($components | Where-Object status -ne 'match').Count) {'unverified'} else {'match'}
    [pscustomobject]@{status=$status;components=$components;detail='Seven required ROM files vs bundled release. Matching bytes do not verify boot or API behavior.'}
}

function Get-BootAssessment($Before,$After,[string]$Crashes,[string]$PidBefore,[string]$PidAfter) {
    $beforeComplete=[string]$Before['sys.boot_completed'] -eq '1'
    $afterComplete=[string]$After['sys.boot_completed'] -eq '1'
    $recovery=[string]$Before['ro.bootmode'] -match '^(recovery|twrp)$' -or [string]$Before['ro.twrp.version'] -ne ''
    $kernelSignature=$Crashes -match 'StackOverflowError' -and $Crashes -match 'PchangerKernel\.invoke'
    $p1=$PidBefore.Trim();$p2=$PidAfter.Trim()
    $restarted=$p1 -match '^\d+$' -and $p2 -match '^\d+$' -and $p1 -ne $p2
    $status=if ($recovery) {'recovery'} elseif ($afterComplete) {'boot-completed'} elseif ($kernelSignature) {'kernel-uid-crash-observed'} elseif ($restarted) {'system-server-restart-observed'} elseif ($Before.Count -eq 0 -and $After.Count -eq 0) {'unverified'} else {'boot-incomplete'}
    [pscustomobject]@{status=$status;beforeCompleted=$beforeComplete;afterCompleted=$afterComplete;bootAnimation=[string]$After['init.svc.bootanim'];systemServerPidBefore=$p1;systemServerPidAfter=$p2;systemServerRestartObserved=$restarted;kernelUidCrashSignatureObserved=$kernelSignature;detail='Bounded log snapshot; a stored crash can be historical. boot-completed is a property observation, not a complete stability test.'}
}

function Get-ProfileFileEvidence([string]$Text) {
    $values=@{}
    foreach ($line in ($Text -split '\r?\n')) {
        if ($line -match '^\s*([A-Za-z0-9_.-]+)\s*=(.*)$') { $values[$Matches[1]]=$Matches[2].Trim() }
    }
    $status=if (-not $values.ContainsKey('schema')) {'unverified'} elseif ($values['schema'] -ne '1') {'unsupported-schema'} else {'schema-supported'}
    [pscustomobject]@{status=$status;schema=$values['schema'];revision=$values['revision'];containsCarriageReturn=$Text.Contains("`r");text=$Text}
}

function Get-ProfileComparison([string]$Primary,[string]$Protected,[string]$PrimaryAfter,[string]$ProtectedAfter) {
    $p=Get-ProfileFileEvidence $Primary;$s=Get-ProfileFileEvidence $Protected
    $pa=Get-ProfileFileEvidence $PrimaryAfter;$sa=Get-ProfileFileEvidence $ProtectedAfter
    $available=$p.status -eq 'schema-supported' -and $s.status -eq 'schema-supported'
    $copies=if (-not $available) {'unverified'} elseif ($Primary -ceq $Protected) {'match'} else {'different'}
    $changed=if ($available -and $pa.status -eq 'schema-supported' -and $sa.status -eq 'schema-supported') { $Primary -cne $PrimaryAfter -or $Protected -cne $ProtectedAfter } else { $null }
    [pscustomobject]@{primarySchema=$p.status;protectedSchema=$s.status;primaryRevision=$p.revision;protectedRevision=$s.revision;copyStatus=$copies;changedDuringCollection=$changed;primaryContainsCR=$p.containsCarriageReturn;protectedContainsCR=$s.containsCarriageReturn;detail='ADB text readback; newline flags describe the captured stream. Java Properties decoding and app-selected fallback are reported separately by the probe.'}
}

function Compare-ObservedValue([string]$Area,$Expected,$Actual,[double]$Tolerance=0) {
    $status='unverified';$e=0.0;$a=0.0
    if ($null -ne $Expected -and [string]$Expected -ne '' -and $null -ne $Actual -and [string]$Actual -ne '' -and [string]$Actual -notmatch '^ERROR ') {
        if ($Tolerance -gt 0) {
            $culture=[Globalization.CultureInfo]::InvariantCulture
            $style=[Globalization.NumberStyles]::Float
            if ([double]::TryParse([Convert]::ToString($Expected,$culture),$style,$culture,[ref]$e) -and [double]::TryParse([Convert]::ToString($Actual,$culture),$style,$culture,[ref]$a) -and -not [double]::IsNaN($e) -and -not [double]::IsInfinity($e) -and -not [double]::IsNaN($a) -and -not [double]::IsInfinity($a)) {
                $status=if ([Math]::Abs($e-$a) -le $Tolerance) {'match'} else {'different'}
            }
        } else { $status=if ([string]$Expected -ceq [string]$Actual) {'match'} else {'different'} }
    }
    [pscustomobject]@{area=$Area;expected=$Expected;observed=$Actual;status=$status}
}

function Get-CpuIdentityEvidence([string]$Text) {
    if (-not $Text -or $Text -match '^ERROR ') { return $null }
    $blocks=[regex]::Split($Text,'(?m)^\s*processor\s*:\s*')
    if ($blocks.Count -lt 2 -or $blocks.Count -gt 33) { return $null }
    $ids=@(for ($i=1;$i -lt $blocks.Count;$i++) {
        $block=$blocks[$i]
        if ($block -notmatch ('^'+($i-1)+'\s*\r?\n')) { return $null }
        $fields=@{}
        foreach ($key in @('implementer','architecture','variant','part','revision')) {
            $rows=[regex]::Matches($block,('(?m)^CPU '+$key+'\s*:\s*(0x[0-9a-fA-F]+|[0-9]+)\s*$'))
            if ($rows.Count -ne 1) { return $null }
            $value=$rows[0].Groups[1].Value
            try { $fields[$key]=if ($value.StartsWith('0x')) {[Convert]::ToInt32($value.Substring(2),16)} else {[Convert]::ToInt32($value,10)} }
            catch { return $null }
        }
        if ($fields.architecture -ne 8 -or $fields.variant -gt 15 -or $fields.revision -gt 15) { return $null }
        '{0:x2}:{1:x3}:{2}:{3}' -f $fields.implementer,$fields.part,$fields.variant,$fields.revision
    })
    return ($ids -join ',')
}

function Get-ExtendedVerification($App) {
    $profile=$App.extendedProfile
    if ($null -eq $profile -or $profile -is [string] -or $App.extendedProfileSchemaValid -ne $true) { return }
    # Use only the profile actually read by this app. Do not substitute the PC's generated plan.
    if ($profile.'hardware.bound' -eq 'true') {
        Compare-ObservedValue 'model' $profile.'hardware.model' $App.build.MODEL
        Compare-ObservedValue 'product' $profile.'hardware.product' $App.build.PRODUCT
        Compare-ObservedValue 'gpu.vendor' $profile.'hardware.gpu.vendor' $App.gpu.GLES20_vendor
        Compare-ObservedValue 'gpu.renderer' $profile.'hardware.gpu.renderer' $App.gpu.GLES20_renderer
        Compare-ObservedValue 'gpu.version' $profile.'hardware.gpu.version' $App.gpu.GLES20_version
        if ($profile.'memory.enabled' -eq 'true') {
            $capacity=0L
            $validCapacity=[long]::TryParse([string]$profile.'memory.totalBytes',[ref]$capacity) -and $capacity -ge 536870912L -and $capacity -le 68719476736L
            if ($validCapacity) { Compare-ObservedValue 'memory.nominalAppTotalBytes' $capacity $App.memory.totalBytes }
            else { Compare-ObservedValue 'memory.nominalAppTotalBytes' $null $App.memory.totalBytes }
        }
    }
    if ($profile.'hardware.bound' -eq 'true' -and $profile.'cpu.enabled' -eq 'true') {
        $count=0
        if ([int]::TryParse([string]$profile.'cpu.coreCount',[ref]$count) -and $count -ge 1 -and $count -le 32) {
            $range=if ($count -eq 1) {'0'} else {'0-'+($count-1)}
            Compare-ObservedValue 'cpu.javaPossible' $range ([string]$App.cpu.possible).Trim()
            Compare-ObservedValue 'cpu.javaPresent' $range ([string]$App.cpu.present).Trim()
            Compare-ObservedValue 'cpu.runtimeAvailableProcessors' $count $App.cpu.runtimeAvailableProcessors
            if ($profile.'cpu.procAvailable' -eq 'true') {
                Compare-ObservedValue 'cpu.javaProcCoreIdentities' $profile.'cpu.identities' (Get-CpuIdentityEvidence ([string]$App.hardware.cpuInfo))
            } else {
                [pscustomobject]@{area='cpu.javaProcCoreIdentities';status='unverified';expected=$null;observed=$null;detail='No supported referenced CPU identities; actual proc view retained.'}
            }
            if ($profile.'cpu.frequencyAvailable' -eq 'true') {
                $freq=@(([string]$profile.'cpu.maxFrequenciesKHz') -split ',')
                $actual=@($App.cpu.maxFrequenciesKHz)
                if ($freq.Count -eq $count) {
                    for ($i=0;$i -lt $count;$i++) {
                        $value=if ($i -lt $actual.Count) {$actual[$i]} else {$null}
                        Compare-ObservedValue ('cpu.javaMaxFrequencyKHz.'+$i) $freq[$i] $value
                    }
                }
            } else {
                [pscustomobject]@{area='cpu.javaMaxFrequencyKHz';status='unverified';expected=$null;observed=$null;detail='No consistent cluster frequency reference; actual sysfs view retained.'}
            }
        }
    }
    if ($profile.'display.enabled' -eq 'true') {
        # Normalize orientation; realSize is logical/overridden, not panel hardware.
        $w=0;$h=0;$ew=0;$eh=0
        if ([int]::TryParse([string]$App.display.realWidth,[ref]$w) -and [int]::TryParse([string]$App.display.realHeight,[ref]$h) -and $w -gt 0 -and $h -gt 0 -and
            [int]::TryParse([string]$profile.'display.width',[ref]$ew) -and [int]::TryParse([string]$profile.'display.height',[ref]$eh) -and $ew -gt 0 -and $eh -gt 0) {
            Compare-ObservedValue 'display.logicalSize' ((@($ew,$eh) | Sort-Object) -join 'x') ((@($w,$h) | Sort-Object) -join 'x')
        } else { Compare-ObservedValue 'display.logicalSize' ($profile.'display.width'+'x'+$profile.'display.height') $null }
        Compare-ObservedValue 'display.dpi' $profile.'display.dpi' $App.display.densityDpi
    }
    if ($profile.'kernel.enabled' -eq 'true') {
        Compare-ObservedValue 'kernel.uname.release' $profile.'kernel.release' $App.runtime.uname.release
        Compare-ObservedValue 'kernel.proc.release' $profile.'kernel.release' ([string]$App.runtime.procRelease).Trim()
        Compare-ObservedValue 'kernel.java.os.version' $profile.'kernel.release' $App.runtime.osVersion
        if ($profile.'kernel.releaseOnly' -ne 'true') { Compare-ObservedValue 'kernel.uname.version' $profile.'kernel.version' $App.runtime.uname.version }
        $base=0.0;$elapsed=0.0;$uptime=0.0
        $style=[Globalization.NumberStyles]::Float;$culture=[Globalization.CultureInfo]::InvariantCulture
        if ([double]::TryParse([string]$profile.'kernel.uptimeBaseMillis',$style,$culture,[ref]$base) -and
            [double]::TryParse([string]$App.runtime.procUptimeElapsedMillis,$style,$culture,[ref]$elapsed) -and
            [double]::TryParse((([string]$App.runtime.procUptime).Trim() -split '\s+')[0],$style,$culture,[ref]$uptime)) {
            Compare-ObservedValue 'kernel.javaProcUptimeSeconds' (($base+$elapsed)/1000) $uptime 1.0
        } else { Compare-ObservedValue 'kernel.javaProcUptimeSeconds' $profile.'kernel.uptimeBaseMillis' $null }
    }
    if ($profile.'gps.enabled' -eq 'true') {
        foreach ($field in @('latitude','longitude','altitude','speed','bearing','accuracy','verticalAccuracy','speedAccuracy','bearingAccuracy')) {
            Compare-ObservedValue ('gps.syntheticGetter.'+$field) $profile.('gps.'+$field) $App.syntheticLocation.getters.$field 0.0001
        }
    }
    if ($profile.'install.enabled' -eq 'true' -and $App.packages -and $App.packages -isnot [string]) {
        foreach ($entry in @($App.packages.PSObject.Properties)) {
            if ($null -eq $entry) { continue }
            if ($profile.'install.perPackage' -ne 'true') {
                Compare-ObservedValue ('install.'+$entry.Name+'.firstMillis') $profile.'install.firstMillis' $entry.Value.firstInstallTime
                Compare-ObservedValue ('install.'+$entry.Name+'.updateMillis') $profile.'install.updateMillis' $entry.Value.lastUpdateTime
            } else {
                $created=0L;$min=0L;$max=0L;$first=0L;$last=0L
                $valid=[long]::TryParse([string]$profile.createdMillis,[ref]$created) -and [long]::TryParse([string]$profile.'install.minDays',[ref]$min) -and [long]::TryParse([string]$profile.'install.maxDays',[ref]$max) -and $min -ge 0 -and $max -ge $min -and $max -le 3650 -and $created -gt 0
                $observed=[long]::TryParse([string]$entry.Value.firstInstallTime,[ref]$first) -and [long]::TryParse([string]$entry.Value.lastUpdateTime,[ref]$last)
                $status=if (-not $valid -or -not $observed) {'unverified'} elseif ($first -gt 0 -and $first -ge ($created-$max*86400000L) -and $first -le ($created-$min*86400000L) -and $last -ge $first -and $last -le $created) {'match'} else {'different'}
                [pscustomobject]@{area=('install.'+$entry.Name+'.timeWindow');expected=('install '+$min+'..'+$max+' days before profile creation; install <= update <= creation');observed=if($observed){"$first / $last"}else{$null};status=$status;detail='Checks bounds and ordering only, not the deterministic per-package random seed.'}
            }
        }
    }
    if ($profile.'step.enabled' -eq 'true' -and $profile.'step.shared' -eq 'true') {
        $events=@($App.stepEvents | Where-Object { $null -ne $_ })
        if ($events.Count -eq 0) { Compare-ObservedValue 'step.sharedSchedule' $profile.'step.base' $null }
        foreach ($event in $events) {
            $base=0.0;$rate=0.0;$epoch=0L;$wall=0L
            $style=[Globalization.NumberStyles]::Float;$culture=[Globalization.CultureInfo]::InvariantCulture
            $valid=[double]::TryParse([string]$profile.'step.base',$style,$culture,[ref]$base) -and $base -ge 0 -and $base -le 10000000 -and [double]::TryParse([string]$profile.'step.perSecond',$style,$culture,[ref]$rate) -and $rate -ge 0 -and $rate -le 10 -and [long]::TryParse([string]$profile.createdMillis,[ref]$epoch) -and $epoch -gt 0 -and [long]::TryParse([string]$event.wallMillis,[ref]$wall) -and $wall -gt 0
            if ($valid) { Compare-ObservedValue 'step.sharedSchedule' ([Math]::Min(16777215,[Math]::Floor($base+[Math]::Max(0,$wall-$epoch)/1000*$rate))) $event.value 1.0 }
            else { Compare-ObservedValue 'step.sharedSchedule' $profile.'step.base' $null }
        }
    }
    Compare-ObservedValue 'uid.ProcessVsOs' $App.uid $App.runtime.osGetuid
}
