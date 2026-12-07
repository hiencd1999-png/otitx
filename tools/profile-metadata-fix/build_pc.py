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
CLASS = 'com/example/fxproject/ext/RecoveryTransaction.class'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*args):
    result = subprocess.run([str(arg) for arg in args], capture_output=True, text=True,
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
    previous = json.loads((ROOT / 'tools/rom-properties-fix/dist/BUILD.json').read_text(encoding='utf-8-sig'))
    assert previous['deployed'] and source_hash == previous['jarSha256'], 'Expected the deployed properties fix as baseline'
    source = work / ('before-' + source_hash + '.jar')
    if not source.exists():
        shutil.copy2(app, source)
    assert sha(source) == source_hash
    cp = ';'.join(map(str, [source, ROOT / 'data/lib/*', ASM / 'asm-9.7.1.jar', ASM / 'asm-tree-9.7.1.jar']))
    run(JAVA / 'javac.exe', '--release', '11', '-encoding', 'UTF-8', '-cp', cp, '-d', classes, *HERE.glob('*.java'))
    run(JAVA / 'java.exe', '-cp', str(classes) + ';' + cp, 'PatchMetadata', source, classes, HERE / 'normalize.sh')
    target = dist / 'OtisTX-changer-metadata-fix.jar'
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as new:
        for info in old.infolist():
            new.writestr(info, (classes / CLASS).read_bytes() if info.filename == CLASS else old.read(info.filename))
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(target) as new:
        assert new.testzip() is None and new.namelist() == old.namelist()
        assert [name for name in old.namelist() if old.read(name) != new.read(name)] == [CLASS]
    test_cp = str(target) + ';' + str(classes) + ';' + str(ROOT / 'tools/rom-properties-fix/work/classes') + ';' + cp
    raw, checked = work / 'commit.sh', work / 'commit-checked.sh'
    tests = run(JAVA / 'java.exe', '-cp', test_cp, 'PatchProperties', target, raw, ROOT / 'tools/rom-properties-fix/cleanup.sh', '--inspect')
    tests += run(JAVA / 'java.exe', '-Xverify:all', '-Dfile.encoding=UTF-8', '-cp', test_cp, 'ProfileGuardTest', raw, checked)
    tests += run(JAVA / 'java.exe', '-Xverify:all', '-cp', test_cp, 'MetadataSnapshotTest')
    for script in (raw, checked):
        tests += run('python', HERE / 'test_metadata.py', script)
        tests += run('python', ROOT / 'tools/rom-properties-fix/test_properties.py', script)
    tests += run('python', ROOT / 'tools/rom-properties-fix/test_deploy.py')
    tests += run('python', ROOT / 'tools/change-fix/test_compat.py', target, target)
    tests += run(JAVA / 'java.exe', '-Xverify:all', '-Dfile.encoding=UTF-8', '-cp', str(target) + ';' + str(ROOT / 'tools/backup-fix/work/classes') + ';' + str(ROOT / 'data/lib/*'),
                 'com.example.fxproject.ext.BackupOutputTest', ROOT / 'tools/backup-fix/fixtures/twrp-data-backup.txt')
    (dist / 'PC-TESTS.log').write_text(tests, encoding='utf-8')
    assert sha(app) == source_hash
    target_hash = sha(target)
    pending = app.with_name('OtisTX-changer-properties.pending.jar')
    shutil.copy2(target, pending)
    assert sha(pending) == target_hash
    report = dict(sourceSha256=source_hash, jarSha256=target_hash, jarArtifact=str(target), deployed=False, staged=True,
                  changedEntries=[CLASS], namespacesRemoved=['org.elixir.*', 'ro.elixir.*'],
                  socManufacturerMapping=True, neutralWallpaperPath='/product/etc/wallpaper.png',
                  snapshotIncludesProduct=True, snapshotIncludesWallpaper=True, deviceRetested=False,
                  tests='PC-TESTS.log', updatedUtc=datetime.now(timezone.utc).isoformat())
    (dist / 'BUILD.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    record = dict(sourceSha256=source_hash, jarSha256=target_hash, buildReport='tools/profile-metadata-fix/dist/BUILD.json')
    (app.parent / 'properties-pending.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
    run('powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ROOT / 'tools/rom-properties-fix/Apply-Patch.ps1', '-ApplyPending')
    print((dist / 'BUILD.json').read_text(encoding='utf-8-sig'))


if __name__ == '__main__':
    main()
