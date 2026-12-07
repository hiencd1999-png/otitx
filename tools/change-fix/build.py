"""Update only the embedded profile compatibility guard; preserve all PC patches."""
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
RESOURCE = 'pchanger-extra/apply-profile.sh'
BASE = '50189effb34bdb24200b79e5782967c1b3e9b407c653fb53e66118ec59864328'
VIEW = '92518a063045940ef1d6ae375e371578617ea602f241a19dd234da35013d721c'
OLD = ('[ "$(sha256sum "$SYSTEM/framework/services.jar" | awk \'{print $1}\')" = "'
       + BASE + '" ] || fail "Install matching Extended services first"')
NEW = '''# Verified Extended services, before/after the OtisTX View patch.
SERVICES_ACTUAL=$(sha256sum "$SYSTEM/framework/services.jar" | awk '{print $1}')
case "$SERVICES_ACTUAL" in
 ''' + BASE + '|' + VIEW + ''') ;;
 *) fail "Install matching Extended services first (services.jar SHA-256: ${SERVICES_ACTUAL:-unavailable})" ;;
esac'''


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def patch_script(data):
    source = data.decode('utf-8')
    if NEW in source:
        assert OLD not in source
        return data
    assert source.count(OLD) == 1, 'Unknown profile guard; refusing patch'
    return source.replace(OLD, NEW).encode('utf-8')


def main():
    jar = source_jar(runtime_root() / 'data/app/OtisTX-changer.jar')
    dist = HERE / 'dist'
    dist.mkdir(parents=True, exist_ok=True)
    report = json.loads((archived_input('tools/view-fix/dist/ROM-BUILD.json')).read_text())
    assert report['baselineServicesSha256'] == BASE
    assert report['patchedServicesSha256'] == VIEW
    assert sha(archived_input('tools/view-fix/work/services.before.jar')) == BASE
    assert sha(archived_input('tools/view-fix/work/services.view.jar')) == VIEW
    with zipfile.ZipFile(ROOT / 'OtisTX-S9-EXP1/BoCai/RomInstall/OtisTX.zip') as rom:
        assert hashlib.sha256(rom.read('otistx-port/payload/system/framework/services.jar')).hexdigest() == VIEW
    source_hash = sha(jar)
    backup = dist / ('before-' + source_hash + '.jar')
    if not backup.exists():
        shutil.copy2(jar, backup)
    assert sha(backup) == source_hash
    target = dist / 'OtisTX-changer-change-fix.jar'
    with zipfile.ZipFile(backup) as old, zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as new:
        for info in old.infolist():
            data = old.read(info.filename)
            new.writestr(info, patch_script(data) if info.filename == RESOURCE else data)
    # Test the exact artifact before publication.
    subprocess.run([sys.executable, str(HERE / 'test_compat.py'), str(backup), str(target)], check=True)
    java = java_bin()
    classes = HERE / 'work'
    classes.mkdir(exist_ok=True)
    cp = str(target) + ';' + str(runtime_libs())
    subprocess.run([str(java / 'javac.exe'), '--release', '11', '-cp', cp, '-d', str(classes),
                    str(HERE / 'ProfileCompatibilityTest.java')], check=True)
    subprocess.run([str(java / 'java.exe'), '-Xverify:all', '-cp', str(classes) + ';' + cp,
                    'ProfileCompatibilityTest'], check=True)
    target_hash = sha(target)
    assert sha(jar) == source_hash, 'Input JAR changed during build'
    result = {'sourceSha256': source_hash, 'jarSha256': target_hash,
              'changedResource': RESOURCE, 'acceptedServicesSha256': [BASE, VIEW],
              'backup': str(backup), 'deployed': False, 'staged': False, 'jarArtifact': str(target),
              'deviceRetested': False, 'tests': 'test_compat.py + ProfileCompatibilityTest passed',
              'updatedUtc': datetime.now(timezone.utc).isoformat()}
    (dist / 'BUILD.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
