"""Build and regression-test the narrow B7 backup validation fix."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from runtime_support import runtime_root, archived_input
from build_support import java_bin, build_tools, runtime_libs, dependency, source_jar
from datetime import datetime, timezone
import hashlib
import json
import os
import shutil
import subprocess
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
JAVA = java_bin()
ASM = build_tools()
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



def main():
    app = source_jar(runtime_root() / 'data/app/OtisTX-changer.jar')
    source_hash = sha(app)
    with zipfile.ZipFile(app) as current:
        if HELPER in current.namelist():
            raise RuntimeError('Input already contains the backup fix; select a pre-patch --source JAR.')
    work, dist = HERE / 'work', HERE / 'dist'
    classes = work / 'classes'
    classes.mkdir(parents=True, exist_ok=True)
    dist.mkdir(exist_ok=True)
    backup = work / ('before-' + source_hash + '.jar')
    backup.parent.mkdir(exist_ok=True)
    if not backup.exists():
        shutil.copy2(app, backup)
    assert sha(backup) == source_hash
    cp = ';'.join(map(str, [backup, runtime_libs(), ASM / 'asm-9.7.1.jar', ASM / 'asm-tree-9.7.1.jar']))
    run(JAVA / 'javac.exe', '--release', '11', '-encoding', 'UTF-8', '-cp', cp, '-d', classes, *HERE.glob('*.java'))
    fixture = HERE / 'fixtures/twrp-data-backup.txt'
    tests = run(JAVA / 'java.exe', '-Xverify:all', '-Dfile.encoding=UTF-8', '-cp', str(backup) + ';' + str(classes) + ';' + str(runtime_libs()),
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
    tests += run(JAVA / 'java.exe', '-Xverify:all', '-Dfile.encoding=UTF-8', '-cp', str(target) + ';' + str(classes) + ';' + str(runtime_libs()),
                 'com.example.fxproject.ext.BackupOutputTest', fixture)
    # Regression for the previous Change compatibility fix against this exact JAR.
    tests += run(sys.executable, ROOT / 'tools/change-fix/test_compat.py', target, target)
    (dist / 'TESTS.log').write_text(tests, encoding='utf-8')
    target_hash = sha(target)
    assert sha(app) == source_hash, 'Runtime JAR changed during build'
    report = dict(sourceSha256=source_hash, jarSha256=target_hash, changedEntries=changed,
                  addedEntries=sorted(added), backup=str(backup), deployed=False, staged=False, jarArtifact=str(target), deviceRetested=False,
                  tests='BackupOutputTest baseline reproduction + patched regression + Change compatibility passed',
                  updatedUtc=datetime.now(timezone.utc).isoformat())
    (dist / 'BUILD.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
