param([switch]$VerifyOnly, [switch]$Background)
$ErrorActionPreference = 'Stop'
if ($Background) {
    $BackgroundArguments = '-NoProfile -ExecutionPolicy Bypass -File "' + $PSCommandPath + '"'
    Start-Process -FilePath 'powershell.exe' -ArgumentList $BackgroundArguments -WindowStyle Hidden | Out-Null
    exit 0
}
$CodeRoot = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot 'RuntimePaths.ps1')
$RuntimeRoot = Get-OtisTXRuntimeRoot $CodeRoot
$JavaExe = Join-Path $RuntimeRoot 'runtime\java\bin\java.exe'
if (!(Test-Path -LiteralPath $JavaExe -PathType Leaf)) {
    $JavaExe = 'C:\Program Files\BellSoft\LibericaJDK-11-Full\bin\java.exe'
}
$AppJar = Join-Path $RuntimeRoot 'data\app\OtisTX-changer.jar'
if (!(Test-Path -LiteralPath $JavaExe -PathType Leaf)) { throw 'Khong tim thay Liberica JDK 11.' }
if (!(Test-Path -LiteralPath $AppJar -PathType Leaf)) { throw 'Khong tim thay OtisTX-changer.jar.' }
$NativeRoot = Join-Path $RuntimeRoot 'data\natives\x64'
foreach ($Name in @('cryptoutils64.dll','libcrypto-3-x64.dll','libwinpthread-1.dll')) {
    $NativeFile = Join-Path $NativeRoot $Name
    if (!(Test-Path -LiteralPath $NativeFile -PathType Leaf)) { throw "Khong tim thay thu vien can thiet: $NativeFile" }
}
if (-not $VerifyOnly -and (Test-Path -LiteralPath (Join-Path $RuntimeRoot 'data\app\view-pending.json'))) {
    & (Join-Path $CodeRoot 'tools\view-fix\Apply-PcPatch.ps1') -ApplyPending
}
if (-not $VerifyOnly -and (Test-Path -LiteralPath (Join-Path $RuntimeRoot 'data\app\properties-pending.json'))) {
    & (Join-Path $CodeRoot 'tools\rom-properties-fix\Apply-Patch.ps1') -ApplyPending
    if (Test-Path -LiteralPath (Join-Path $RuntimeRoot 'data\app\properties-pending.json')) {
        throw 'Close the current tool before reopening it to apply the properties update.'
    }
}
$LogRoot = Join-Path $RuntimeRoot 'data\extended\logs'
$SessionName = 'launcher-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + [Guid]::NewGuid().ToString('N').Substring(0,8)
$OutLog = Join-Path $LogRoot ($SessionName + '.stdout.log')
$ErrLog = Join-Path $LogRoot ($SessionName + '.stderr.log')
$JvmLog = Join-Path $LogRoot ($SessionName + '.jvm.log')
$Arguments = '"-Dpchanger.root=' + $RuntimeRoot + '" "-Duser.dir=' + $RuntimeRoot + '" -Dfile.encoding=UTF-8 "-XX:ErrorFile=' + $JvmLog + '" -cp "' + $AppJar + ';' + (Join-Path $RuntimeRoot 'data\lib\*') + '" com.example.fxproject.ext.OriginalLauncher'
if ($VerifyOnly) {
    [pscustomobject]@{ CodeRoot=$CodeRoot; Root=$RuntimeRoot; JarSha256=(Get-FileHash -LiteralPath $AppJar -Algorithm SHA256).Hash; NativeRoot=$NativeRoot; LogRoot=$LogRoot; Arguments=$Arguments }
    exit 0
}
New-Item -ItemType Directory -Path $LogRoot -Force | Out-Null
$AppProcess = Start-Process -FilePath $JavaExe -ArgumentList $Arguments -WorkingDirectory $RuntimeRoot -WindowStyle Hidden -RedirectStandardOutput $OutLog -RedirectStandardError $ErrLog -PassThru
[pscustomobject]@{ Started=(Get-Date).ToString('o'); ProcessId=$AppProcess.Id; JarSha256=(Get-FileHash -LiteralPath $AppJar -Algorithm SHA256).Hash; Stdout=$OutLog; Stderr=$ErrLog; JvmError=$JvmLog } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $LogRoot 'latest-session.json') -Encoding UTF8
# Keep the redirecting host alive so it captures output for the entire app session.
$AppProcess.WaitForExit()
