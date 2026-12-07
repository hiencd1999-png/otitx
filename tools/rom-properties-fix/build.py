"""Remove Elixir build properties within the existing recovery transaction."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import shutil
import subprocess
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
JAVA = Path(r'C:\Program Files\BellSoft\LibericaJDK-11-Full\bin')
ASM = Path(r'D:\[12]-Pchanger-S9-4.4\pchanger-extended\build-tools')
RESOURCE = 'pchanger-extra/apply-profile.sh'
CLASS = 'com/example/fxproject/ext/RecoveryTransaction.class'
OLD = '''grep -q '^org.elixir.version=2.0' "$SYSTEM/build.prop" || fail "Requires Elixir 2.0"'''
NEW = '''grep -q '^ro.build.version.sdk=32$' "$SYSTEM/build.prop" || fail "Requires matching Android 12L API 32 ROM"'''


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*args):
    result = subprocess.run([str(a) for a in args], capture_output=True, text=True,
                            encoding='utf-8', errors='replace', timeout=120)
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    print(result.stdout.strip(), flush=True)
    return result.stdout + result.stderr


def main():
    work, dist = HERE / 'work', HERE / 'dist'
    classes = work / 'classes'
    classes.mkdir(parents=True, exist_ok=True)
    dist.mkdir(exist_ok=True)
    app = ROOT / 'data/app/OtisTX-changer.jar'
    source_hash = sha(app)
    source = work / ('before-' + source_hash + '.jar')
    if not source.exists():
        shutil.copy2(app, source)
    assert sha(source) == source_hash
    cp = ';'.join(map(str, [source, ROOT / 'data/lib/*', ASM / 'asm-9.7.1.jar', ASM / 'asm-tree-9.7.1.jar']))
    run(JAVA / 'javac.exe', '--release', '11', '-encoding', 'UTF-8', '-cp', cp, '-d', classes, *HERE.glob('*.java'))
    run(JAVA / 'java.exe', '-cp', str(classes) + ';' + cp, 'PatchProperties', source, classes, HERE / 'cleanup.sh')
    target = dist / 'OtisTX-changer-properties-fix.jar'
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as new:
        for info in old.infolist():
            data = old.read(info.filename)
            if info.filename == RESOURCE:
                text = data.decode('utf-8')
                assert text.count(OLD) == 1, 'Unknown or already patched ROM guard'
                data = text.replace(OLD, NEW).encode('utf-8')
            elif info.filename == CLASS:
                data = (classes / CLASS).read_bytes()
            new.writestr(info, data)
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(target) as new:
        assert new.testzip() is None and old.namelist() == new.namelist()
        changed = [name for name in old.namelist() if old.read(name) != new.read(name)]
        assert set(changed) == {RESOURCE, CLASS}, changed
        assert new.read(RESOURCE).decode().replace(NEW, OLD).encode() == old.read(RESOURCE)
    test_cp = str(target) + ';' + str(classes) + ';' + cp
    script = work / 'commit.sh'
    tests = run(JAVA / 'java.exe', '-cp', test_cp, 'PatchProperties', target, script, HERE / 'cleanup.sh', '--inspect')
    tests += run('python', HERE / 'test_properties.py', script)
    checked = work / 'commit-checked.sh'
    tests += run(JAVA / 'java.exe', '-Xverify:all', '-Dfile.encoding=UTF-8', '-cp', test_cp, 'ProfileGuardTest', script, checked)
    tests += run('python', HERE / 'test_properties.py', checked)
    tests += run('python', HERE / 'test_deploy.py')
    tests += run('python', ROOT / 'tools/change-fix/test_compat.py', target, target)
    tests += run(JAVA / 'java.exe', '-Xverify:all', '-Dfile.encoding=UTF-8', '-cp', str(target) + ';' + str(ROOT / 'tools/backup-fix/work/classes') + ';' + str(ROOT / 'data/lib/*'),
                 'com.example.fxproject.ext.BackupOutputTest', ROOT / 'tools/backup-fix/fixtures/twrp-data-backup.txt')
    (dist / 'TESTS.log').write_text(tests, encoding='utf-8')
    target_hash = sha(target)
    assert sha(app) == source_hash, 'Runtime changed during build'
    pending = app.with_name('OtisTX-changer-properties.pending.jar')
    shutil.copy2(target, pending)
    assert sha(pending) == target_hash
    report = dict(sourceSha256=source_hash, jarSha256=target_hash, changedEntries=changed,
                  jarArtifact=str(target), deployed=False, staged=True, deviceRetested=False,
                  namespacesRemoved=['org.elixir.*', 'ro.elixir.*'], snapshotIncludesProduct=True,
                  tests='properties cleanup + JVM/ROM guards + Change compatibility + B7 backup regression passed',
                  updatedUtc=datetime.now(timezone.utc).isoformat())
    (dist / 'BUILD.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    (app.parent / 'properties-pending.json').write_text(json.dumps(dict(sourceSha256=source_hash, jarSha256=target_hash), indent=2) + '\n', encoding='utf-8')
    run('powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', HERE / 'Apply-Patch.ps1', '-ApplyPending')
    print((dist / 'BUILD.json').read_text(encoding='utf-8-sig'))


if __name__ == '__main__':
    main()
