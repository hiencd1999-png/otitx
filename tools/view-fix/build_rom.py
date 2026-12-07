"""Build an exact-baseline Shopee capture patch and its recovery rollback ZIP."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from runtime_support import runtime_root, archived_input
from build_support import java_bin, build_tools, runtime_libs, dependency, source_jar
import hashlib
import json
import re
import subprocess
import zipfile

HERE = Path(__file__).resolve().parent
WORK = HERE / 'work'
DIST = HERE / 'dist'
TOOLS = build_tools()
JAVA = java_bin() / 'java.exe'
BASE_SHA = '50189effb34bdb24200b79e5782967c1b3e9b407c653fb53e66118ec59864328'
CLASS = 'com/android/server/wm/WindowState.smali'
CP = ';'.join(str(TOOLS / n) for n in [
    'smali-baksmali-3.0.9.jar', 'smali-dexlib2-3.0.9.jar',
    'smali-3.0.9.jar', 'smali-util-3.0.9.jar', 'guava-27.1-android.jar',
    'jcommander-1.64.jar', 'antlr-3.5.2.jar', 'antlr-runtime-3.5.2.jar',
    'stringtemplate-3.2.1.jar', 'antlr-2.7.7.jar'])


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(*args):
    result = subprocess.run([str(x) for x in args], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)


def disassemble(dex, output):
    run(JAVA, '-Xmx3g', '-cp', CP, 'com.android.tools.smali.baksmali.Main',
        'disassemble', '--api', '32', '-j', '4', '-o', output, dex)


def installer(expected, target, operation):
    return f'''#!/sbin/sh
set -eu
OUTFD=$2
ZIP=$3
say() {{ echo "ui_print $*" > /proc/self/fd/$OUTFD; echo ui_print > /proc/self/fd/$OUTFD; }}
fail() {{ say "ERROR: $*"; exit 1; }}
[ -n "$(getprop ro.twrp.version)" ] || fail "Requires TWRP recovery; Android install is refused"
case "$(getprop ro.product.device)" in starlte|starltexx) ;; *) fail "Requires Samsung S9 starlte recovery" ;; esac
BLOCK=/dev/block/platform/11120000.ufs/by-name/SYSTEM
[ -b "$BLOCK" ] || fail "Expected SYSTEM block not found"
mkdir -p /system_root
CURRENT=$(awk '$2=="/system_root" {{print $1}}' /proc/mounts)
if [ -z "$CURRENT" ]; then
 mount -t ext4 -o rw "$BLOCK" /system_root || fail "Cannot mount SYSTEM"
else
 [ "$(readlink -f "$CURRENT")" = "$(readlink -f "$BLOCK")" ] || fail "Wrong SYSTEM mount source"
 mount -o remount,rw /system_root || fail "Cannot remount SYSTEM"
fi
SYSTEM=/system_root/system
DEST="$SYSTEM/framework/services.jar"
[ -f "$DEST" ] && [ ! -L "$DEST" ] || fail "Missing/unsupported services.jar"
ACTUAL=$(sha256sum "$DEST" | awk '{{print $1}}')
if [ "$ACTUAL" = "{target}" ]; then say "Already {operation}"; exit 0; fi
[ "$ACTUAL" = "{expected}" ] || fail "Wrong ROM baseline: $ACTUAL; no files changed"
STAGED="$DEST.otistx-view-new"
[ ! -e "$STAGED" ] || fail "Pending staged file exists; inspect it first"
trap 'rm -f "$STAGED"' EXIT HUP INT TERM
unzip -p "$ZIP" services.jar > "$STAGED" || fail "Cannot extract services.jar"
[ "$(sha256sum "$STAGED" | awk '{{print $1}}')" = "{target}" ] || fail "Staged payload hash mismatch"
chown 0:0 "$STAGED"
chmod 0644 "$STAGED"
chcon -v u:object_r:system_file:s0 "$STAGED" >/tmp/otistx-view-chcon.log 2>&1 || true
LABEL=$(ls -Zd "$STAGED" | awk '{{for(i=1;i<=NF;i++) if($i ~ /^[^:]+:object_r:[^:]+:s0$/) {{print $i; exit}}}}')
[ "$LABEL" = "u:object_r:system_file:s0" ] || fail "SELinux label mismatch"
BACKUP="$DEST.otistx-view-{expected[:16]}.bak"
if [ -e "$BACKUP" ]; then
 [ "$(sha256sum "$BACKUP" | awk '{{print $1}}')" = "{expected}" ] || fail "Existing backup hash mismatch"
else
 cp -p "$DEST" "$BACKUP" || fail "Cannot back up services.jar"
 [ "$(sha256sum "$BACKUP" | awk '{{print $1}}')" = "{expected}" ] || fail "Backup hash mismatch"
fi
sync
mv -f "$STAGED" "$DEST" || fail "Cannot replace services.jar"
sync
if [ "$(sha256sum "$DEST" | awk '{{print $1}}')" != "{target}" ]; then
 cp -p "$BACKUP" "$DEST"
 sync
 fail "Readback mismatch; original restored"
fi
trap - EXIT HUP INT TERM
say "OtisTX View: {operation}"
say "Applies to com.shopee.vn windows only; device capture policy is retained"
say "No data wipe. Reboot Android manually after successful installation."
'''


def package(name, payload, expected, target, operation):
    script = installer(expected, target, operation)
    path = DIST / name
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        info = zipfile.ZipInfo('META-INF/com/google/android/update-binary')
        info.external_attr = 0o100755 << 16
        z.writestr(info, script.encode())
        z.writestr('META-INF/com/google/android/updater-script', '# Executed by update-binary\n')
        z.writestr('services.jar', payload)
        z.writestr('services.jar.sha256', target + '\n')
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        assert sha(z.read('services.jar')) == target
    return {'file': name, 'sha256': sha(path.read_bytes()), 'expectedServicesSha256': expected,
            'targetServicesSha256': target, 'bytes': path.stat().st_size}


def main():
    DIST.mkdir(parents=True, exist_ok=True)
    baseline = (WORK / 'services.before.jar').read_bytes()
    assert sha(baseline) == BASE_SHA, 'Refusing unknown baseline'
    before = WORK / 'rom-before'
    after = WORK / 'rom-after'
    dex = WORK / 'classes2.dex'
    disassemble(dex, before)
    path = before / CLASS
    text = path.read_text(encoding='utf-8')
    match = re.search(r'^\.method isSecureLocked\(\)Z\n.*?^\.end method', text, re.M | re.S)
    assert match, 'Missing expected method'
    original = match.group()
    assert '.registers 5' in original
    assert original.count('    if-eqz v0, :cond_a') == 1
    assert 'DevicePolicyCache;->isScreenCaptureAllowed(IZ)Z' in original
    injected = '''
    # OtisTX View: only Shopee app windows may bypass their own FLAG_SECURE.
    # Continue into the original device policy check even for Shopee.
    invoke-virtual {p0}, Lcom/android/server/wm/WindowState;->getOwningPackage()Ljava/lang/String;

    move-result-object v0

    const-string v2, "com.shopee.vn"

    invoke-virtual {v2, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z

    move-result v0

    if-nez v0, :cond_a
'''
    modified = original.replace('    if-eqz v0, :cond_a', '    if-eqz v0, :cond_a\n' + injected)
    (WORK / 'isSecureLocked.before.smali').write_text(original + '\n', encoding='utf-8')
    (WORK / 'isSecureLocked.after.smali').write_text(modified + '\n', encoding='utf-8')
    path.write_text(text[:match.start()] + modified + text[match.end():], encoding='utf-8', newline='\n')
    rebuilt = WORK / 'classes2.view.dex'
    run(JAVA, '-Xmx3g', '-cp', CP, 'com.android.tools.smali.smali.Main',
        'assemble', '--api', '32', '-j', '4', '-o', rebuilt, before)
    disassemble(rebuilt, after)
    # Compare canonical disassembly. Only WindowState may have changed.
    changed = []
    for file in before.rglob('*.smali'):
        rel = file.relative_to(before)
        assert (after / rel).exists()
        expected_text = text if rel.as_posix() == CLASS else file.read_text(encoding='utf-8')
        actual_text = (after / rel).read_text(encoding='utf-8')
        if expected_text != actual_text:
            changed.append(rel.as_posix())
    assert changed == [CLASS], f'Unexpected changed classes: {changed[:30]}'
    assert len(list(before.rglob('*.smali'))) == len(list(after.rglob('*.smali')))
    # Restore baseline disassembly so the build is reproducible.
    path.write_text(text, encoding='utf-8', newline='\n')
    patched = WORK / 'services.view.jar'
    with zipfile.ZipFile(WORK / 'services.before.jar') as old, zipfile.ZipFile(patched, 'w', zipfile.ZIP_DEFLATED) as new:
        for info in old.infolist():
            new.writestr(info, rebuilt.read_bytes() if info.filename == 'classes2.dex' else old.read(info.filename))
    with zipfile.ZipFile(WORK / 'services.before.jar') as old, zipfile.ZipFile(patched) as new:
        assert new.testzip() is None
        assert old.namelist() == new.namelist()
        assert [n for n in old.namelist() if old.read(n) != new.read(n)] == ['classes2.dex']
    payload = patched.read_bytes()
    patched_sha = sha(payload)
    records = [package('OtisTX-View-Shopee-S9.zip', payload, BASE_SHA, patched_sha, 'installed'),
               package('OtisTX-View-Shopee-S9-ROLLBACK.zip', baseline, patched_sha, BASE_SHA, 'rolled back')]
    report = {'baselineServicesSha256': BASE_SHA, 'patchedServicesSha256': patched_sha,
              'changedDexEntries': ['classes2.dex'], 'changedClasses': changed,
              'changedMethods': ['WindowState.isSecureLocked()Z'], 'allowedPackage': 'com.shopee.vn',
              'devicePolicyRetained': True, 'installedOnDevice': False, 'packages': records}
    (DIST / 'ROM-BUILD.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2), flush=True)


if __name__ == '__main__':
    main()
