"""Build, regression-test, and deploy the narrow B7 backup validation fix."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import os
import shutil
import subprocess
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
JAVA = Path(r'C:\Program Files\BellSoft\LibericaJDK-11-Full\bin')
ASM = Path(r'D:\[12]-Pchanger-S9-4.4\pchanger-extended\build-tools')
HOOK = 'com/example/fxproject/ext/AutomationHooks.class'
HELPER = 'com/example/fxproject/ext/BackupOutput.class'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*args):
    result = subprocess.run([str(a) for a in args], capture_output=True, text=True,
                            encoding='utf-8', errors='replace', timeout=90)
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    print(result.stdout.strip(), flush=True)
    return result.stdout + result.stderr


def idle():
    command = ("@(Get-CimInstance Win32_Process | Where-Object { "
               "$_.Name -match '^javaw?\\.exe$' -and $_.CommandLine -and "
               "($_.CommandLine.Contains('OtisTX-changer.jar') -or "
               "$_.CommandLine.Contains('com.example.fxproject.ext.OriginalLauncher')) }).Count")
    count = subprocess.check_output(['powershell.exe', '-NoProfile', '-Command', command], text=True)
    if int(count.strip()):
        raise RuntimeError('Close OtisTX before updating its JAR; no processes were stopped')


def main():
    idle()
    app = ROOT / 'data/app/OtisTX-changer.jar'
    source_hash = sha(app)
    with zipfile.ZipFile(app) as current:
        if HELPER in current.namelist():
            report = json.loads((HERE / 'dist/BUILD.json').read_text())
            assert report['jarSha256'] == source_hash and report['deployed'], 'Unrecognized already-patched JAR'
            print('Backup fix already deployed and verified: ' + source_hash)
            return
    work, dist = HERE / 'work', HERE / 'dist'
    classes = work / 'classes'
    classes.mkdir(parents=True, exist_ok=True)
    dist.mkdir(exist_ok=True)
    backup = ROOT / 'data/app/backups' / ('backup-validation-' + source_hash + '.jar')
    backup.parent.mkdir(exist_ok=True)
    if not backup.exists():
        shutil.copy2(app, backup)
    assert sha(backup) == source_hash
    cp = ';'.join(map(str, [backup, ROOT / 'data/lib/*', ASM / 'asm-9.7.1.jar', ASM / 'asm-tree-9.7.1.jar']))
    run(JAVA / 'javac.exe', '--release', '11', '-encoding', 'UTF-8', '-cp', cp, '-d', classes, *HERE.glob('*.java'))
    fixture = HERE / 'fixtures/twrp-data-backup.txt'
    tests = run(JAVA / 'java.exe', '-Xverify:all', '-Dfile.encoding=UTF-8', '-cp', str(backup) + ';' + str(classes) + ';' + str(ROOT / 'data/lib/*'),
                'com.example.fxproject.ext.BackupOutputTest', fixture, '--before')
    run(JAVA / 'java.exe', '-cp', str(classes) + ';' + cp, 'PatchBackup', backup, classes)
    target = dist / 'OtisTX-changer-backup-fix.jar'
    with zipfile.ZipFile(backup) as old, zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as new:
        for info in old.infolist():
            data = (classes / HOOK).read_bytes() if info.filename == HOOK else old.read(info.filename)
            new.writestr(info, data)
        new.write(classes / HELPER, HELPER)
    with zipfile.ZipFile(backup) as old, zipfile.ZipFile(target) as new:
        assert new.testzip() is None
        assert len(new.namelist()) == len(set(new.namelist()))
        changed = [name for name in old.namelist() if old.read(name) != new.read(name)]
        added = set(new.namelist()) - set(old.namelist())
        assert changed == [HOOK], changed
        assert added == {HELPER}, added
    tests += run(JAVA / 'java.exe', '-Xverify:all', '-Dfile.encoding=UTF-8', '-cp', str(target) + ';' + str(classes) + ';' + str(ROOT / 'data/lib/*'),
                 'com.example.fxproject.ext.BackupOutputTest', fixture)
    # Regression for the previous Change compatibility fix against this exact JAR.
    tests += run('python', ROOT / 'tools/change-fix/test_compat.py', target, target)
    (dist / 'TESTS.log').write_text(tests, encoding='utf-8')
    target_hash = sha(target)
    idle()
    assert sha(app) == source_hash, 'Runtime JAR changed during build'
    pending = app.with_suffix('.backup-fix.pending')
    shutil.copy2(target, pending)
    assert sha(pending) == target_hash
    os.replace(pending, app)
    assert sha(app) == target_hash
    manifest = ROOT / 'SHA256SUMS.json'
    sums = json.loads(manifest.read_text(encoding='utf-8-sig'))
    sums['pcJarSha256'] = target_hash
    entries = [entry for entry in sums['files'] if entry['path'].replace('\\', '/') == 'data/app/OtisTX-changer.jar']
    assert len(entries) == 1
    entries[0].update(sha256=target_hash, bytes=app.stat().st_size)
    manifest.write_text(json.dumps(sums, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    report = dict(sourceSha256=source_hash, jarSha256=target_hash, changedEntries=changed,
                  addedEntries=sorted(added), backup=str(backup), deployed=True, deviceRetested=False,
                  tests='BackupOutputTest baseline reproduction + patched regression + Change compatibility passed',
                  updatedUtc=datetime.now(timezone.utc).isoformat())
    (dist / 'BUILD.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
