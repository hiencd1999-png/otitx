"""Offline build and meaningful core tests. Never deploys, patches ROMs, or contacts ADB."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from build_support import java_tool, dependency
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def main():
    out = HERE / 'dist'
    out.mkdir(exist_ok=True)
    # Invalidate prior acceptance first; a failed rerun must not leave a stale success report.
    report_path = out / 'BUILD.json'
    report_path.write_text(json.dumps({'status': 'RUNNING', 'deviceAcceptance': 'NOT_RUN'}), encoding='utf-8')
    work = HERE / 'work'
    work.mkdir(exist_ok=True)
    run = Path(tempfile.mkdtemp(prefix='run-', dir=work))
    classes, tests, android_classes = run / 'core', run / 'tests', run / 'android'
    for folder in (classes, tests, android_classes):
        folder.mkdir()
    javac = java_tool('javac')
    java = java_tool('java')
    gson = dependency('runtime-lib/gson-2.10.1.jar')
    sdk = dependency('android-sdk/platforms/android-35/android.jar')
    lock = json.loads((HERE / 'dependency-lock.json').read_text(encoding='utf-8'))
    assert digest(gson) == lock['gson']['sha256'], 'Local Gson differs from reviewed dependency'
    assert digest(sdk) == lock['androidSdk']['sha256'], 'Local Android SDK differs from reviewed compile reference'
    source = sorted((HERE / 'src').rglob('*.java'))
    test_source = sorted((HERE / 'tests').rglob('*.java'))
    android_source = sorted((HERE / 'android').rglob('*.java'))
    logs = []

    def execute(*args):
        p = subprocess.run([str(x) for x in args], capture_output=True, encoding='utf-8', errors='replace', timeout=90)
        logs.append(p.stdout + p.stderr)
        (out / 'TESTS.log').write_text('\n'.join(logs), encoding='utf-8')
        if p.returncode:
            raise RuntimeError(p.stdout + p.stderr)
        return p.stdout

    execute(javac, '--release', '8', '-encoding', 'UTF-8', '-Xlint:all', '-cp', gson, '-d', classes, *source)
    cp = os.pathsep.join(map(str, (classes, gson)))
    execute(javac, '--release', '8', '-encoding', 'UTF-8', '-Xlint:all', '-cp', cp, '-d', tests, *test_source)
    result = execute(java, '-Xverify:all', '-cp', os.pathsep.join(map(str, (tests, classes, gson))), 'com.otistx.profile.CoreTests', run / 'disk-state', HERE / 'contracts')
    print(result.strip())
    execute(javac, '--release', '8', '-encoding', 'UTF-8', '-Xlint:all', '-cp', os.pathsep.join(map(str, (classes, gson, sdk))), '-d', android_classes, *android_source)
    jar = out / 'otistx-profile-core.jar'
    # Fixed ZIP metadata for deterministic artifacts. Tests and policy fixtures are excluded.
    with zipfile.ZipFile(jar, 'w', zipfile.ZIP_DEFLATED) as archive:
        for directory in (classes, android_classes):
            for file in sorted(directory.rglob('*.class')):
                entry = zipfile.ZipInfo(file.relative_to(directory).as_posix(), (2026, 1, 1, 0, 0, 0))
                entry.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(entry, file.read_bytes())
    with zipfile.ZipFile(jar) as archive:
        assert archive.testzip() is None
        assert not any('CoreTests' in name or 'fixture' in name for name in archive.namelist())
    contracts = sorted((HERE / 'contracts').glob('*.json'))
    for file in contracts:
        json.loads(file.read_text(encoding='utf-8'))
    baseline = json.loads((HERE / 'contracts/starlte-baseline.pending.json').read_text(encoding='utf-8'))
    assert baseline['verified_real_mode'] is False and baseline['templates'] == {}
    matrix = json.loads((HERE / 'contracts/capability-matrix.json').read_text(encoding='utf-8'))
    assert all(row['integration_status'] != 'DEVICE_VERIFIED' for row in matrix['sources'].values())
    for row in matrix['sources'].values():
        assert row['capability'] in {'VIRTUALIZED', 'PARTIAL', 'OBSERVE_ONLY', 'UNSUPPORTED'}
        assert all(key in row for key in ('expected', 'comparison', 'evidence', 'target_capability'))
    dependencies = {str(gson.relative_to(ROOT)): digest(gson), str(sdk.relative_to(ROOT)): digest(sdk)}
    report = {
        'status': 'PASSED', 'updatedUtc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'coreTests': result.strip(), 'androidAdapter': 'COMPILE_CHECKED_API_35_SDK_NOT_DEVICE_TESTED',
        'targetRomApi': 32, 'androidApi32SoongBuild': 'NOT_RUN_SOURCE_TREE_MISSING',
        'deviceAcceptance': 'NOT_RUN', 'romIntegrated': False,
        'realDeviceModeScope': 'RESOLVER_FALLBACK_ONLY_LEGACY_HOOK_INTEGRATION_PENDING',
        'safeModeScope': 'CORE_FAILED_BOOT_RECOVERY_NOT_FULL_ROM_BOOTLOOP_RECOVERY',
        'jarSha256': digest(jar), 'dependencies': dependencies,
        'sourceSha256': {str(p.relative_to(HERE)): digest(p) for p in source + test_source + android_source + contracts + [HERE / 'build.py', HERE / 'prepare_contracts.py', HERE / 'Android.bp', HERE / 'dependency-lock.json']},
        'productionProfileActivation': 'BLOCKED_UNTIL_TRUSTED_REAL_BASELINE',
    }
    report_path.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    bundle = out / 'OtisTX-starlte-Profile-Core-DEV.zip'
    packaged = source + test_source + android_source + contracts
    packaged += [HERE / name for name in ('build.py', 'prepare_contracts.py', 'Android.bp', 'dependency-lock.json', 'README.md', 'V1-SCOPE.md', 'ROM-INTEGRATION.md')]
    packaged += [jar, report_path, out / 'TESTS.log']
    with zipfile.ZipFile(bundle, 'w', zipfile.ZIP_DEFLATED) as archive:
        for file in sorted(packaged):
            entry = zipfile.ZipInfo('platform/profile-core/' + file.relative_to(HERE).as_posix(), (2026, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(entry, file.read_bytes())
        for relative in ('build.py', 'build-targets.json', 'tools/build_support.py', 'tools/runtime_support.py', 'tools/source_readiness.py', 'dependencies/lock.json', 'dependencies/import-local.py', 'dependencies/bootstrap.py', 'dependencies/README.md', 'docs/SOURCE-BUILD.md', 'docs/SOURCE-READINESS.json'):
            entry = zipfile.ZipInfo(relative, (2026, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(entry, (ROOT / relative).read_bytes())
    with zipfile.ZipFile(bundle) as archive:
        assert archive.testzip() is None
    (out / (bundle.name + '.sha256')).write_text(digest(bundle) + '  ' + bundle.name + '\n', encoding='ascii')
    print(jar)


if __name__ == '__main__':
    main()
