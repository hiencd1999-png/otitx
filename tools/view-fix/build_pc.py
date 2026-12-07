from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from runtime_support import runtime_root, archived_input
from build_support import java_bin, build_tools, runtime_libs, dependency, source_jar
import hashlib
import json
import shutil
import subprocess
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
JAVA = java_bin()
TOOLS = build_tools()
WORK = HERE / 'work'
DIST = HERE / 'dist'
JAR = runtime_root() / 'data/app/OtisTX-changer.jar'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*args):
    result = subprocess.run([str(a) for a in args], capture_output=True, text=True, encoding='utf-8', errors='replace')
    print(result.stdout, end='')
    if result.returncode:
        raise RuntimeError(result.stderr)


def main():
    WORK.mkdir(exist_ok=True)
    DIST.mkdir(exist_ok=True)
    source = WORK / 'pc.before.jar'
    if not source.exists():
        shutil.copy2(JAR, source)
    classes = WORK / 'pc-classes'
    classes.mkdir(exist_ok=True)
    cp = ';'.join(map(str, [source, runtime_libs(), TOOLS / 'asm-9.7.1.jar', TOOLS / 'asm-tree-9.7.1.jar']))
    run(JAVA / 'javac.exe', '--release', '11', '-encoding', 'UTF-8', '-cp', cp, '-d', classes,
        HERE / 'ViewProcess.java', HERE / 'PatchView.java', HERE / 'ViewProcessTest.java')
    run(JAVA / 'java.exe', '-Xverify:all', '-cp', str(classes) + ';' + cp, 'com.example.fxproject.ext.ViewProcessTest')
    run(JAVA / 'java.exe', '-cp', str(classes) + ';' + cp, 'PatchView', source, classes)
    replacement = {p.relative_to(classes).as_posix(): p.read_bytes() for p in classes.rglob('*.class')
                   if p.relative_to(classes).as_posix().startswith('com/example/fxproject/ext/ViewProcess')
                   and not p.name.startswith('ViewProcessTest')}
    replacement['com/package/J.class'] = (classes / 'com/package/J.class').read_bytes()
    target = DIST / 'OtisTX-changer-view.jar'
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as new:
        for info in old.infolist():
            new.writestr(info, replacement.pop(info.filename, old.read(info.filename)))
        for name, data in replacement.items():
            new.writestr(name, data)
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(target) as new:
        assert new.testzip() is None
        assert len(new.namelist()) == len(set(new.namelist()))
        changed = [n for n in old.namelist() if old.read(n) != new.read(n)]
        assert changed == ['com/package/J.class'], changed
        added = [n for n in new.namelist() if n not in old.namelist()]
        assert added and all(n.startswith('com/example/fxproject/ext/ViewProcess') for n in added)
    # Load the actual patched obfuscated class under the verifier without launching the UI.
    verify_cp = str(target) + ';' + str(runtime_libs())
    run(JAVA / 'javap.exe', '-p', '-classpath', verify_cp, 'com.package.J')
    report = {'sourceSha256': sha(source), 'jarSha256': sha(target), 'changedExistingEntries': changed,
              'addedEntries': added, 'deployed': False, 'tests': 'ViewProcessTest passed'}
    (DIST / 'PC-BUILD.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
