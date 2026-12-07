from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from runtime_support import runtime_root, archived_input
from build_support import java_bin, build_tools, runtime_libs, dependency, source_jar
"""Build the isolated, permission-free measurement APK using existing local SDK tools."""
import hashlib
import json
import pathlib
import subprocess
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent
SOURCE = ROOT / 'measurement'
WORK = ROOT / 'work/measurement'
TOOLS = build_tools()
JAVA = java_bin()
SDK = TOOLS / 'android-build-tools-34/android-14'
ANDROID = Path(__file__).resolve().parents[2] / 'dependencies/android-sdk/platforms/android-35/android.jar'


def ensure_sdk():
    dependency('android-sdk/platforms/android-35/android.jar')


def run(*args):
    result = subprocess.run([str(x) for x in args], capture_output=True, encoding='utf-8', errors='replace')
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    return result.stdout


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    ensure_sdk()
    classes, dex = WORK / 'classes', WORK / 'dex'
    classes.mkdir(exist_ok=True)
    dex.mkdir(exist_ok=True)
    run(JAVA / 'javac.exe', '--release', '8', '-encoding', 'UTF-8', '-cp', ANDROID,
        '-d', classes, SOURCE / 'MeasureActivity.java')
    run(JAVA / 'java.exe', '-cp', TOOLS / 'r8-8.3.37.jar', 'com.android.tools.r8.D8',
        '--min-api', '21', '--lib', ANDROID, '--output', dex, *classes.rglob('*.class'))
    unsigned = WORK / 'unsigned.apk'
    run(SDK / 'aapt.exe', 'package', '-f', '-M', SOURCE / 'AndroidManifest.xml', '-I', ANDROID, '-F', unsigned)
    with zipfile.ZipFile(unsigned, 'a', zipfile.ZIP_DEFLATED) as apk:
        apk.write(dex / 'classes.dex', 'classes.dex')
    aligned = WORK / 'aligned.apk'
    run(SDK / 'zipalign.exe', '-f', '4', unsigned, aligned)
    key = runtime_root() / 'private/keys/local-measurement.p12'
    key.parent.mkdir(parents=True, exist_ok=True)
    if not key.exists():
        run(JAVA / 'keytool.exe', '-genkeypair', '-keystore', key, '-storetype', 'PKCS12',
            '-storepass', 'android', '-keypass', 'android', '-alias', 'measure', '-keyalg', 'RSA',
            '-keysize', '2048', '-validity', '3650', '-dname', 'CN=Local Offline Measurement')
    apk = WORK / 'Local-Measurement.apk'
    signer = SDK / 'lib/apksigner.jar'
    run(JAVA / 'java.exe', '-jar', signer, 'sign', '--ks', key, '--ks-pass', 'pass:android', '--out', apk, aligned)
    verified = run(JAVA / 'java.exe', '-jar', signer, 'verify', '--verbose', apk)
    badging = run(SDK / 'aapt.exe', 'dump', 'badging', apk)
    permissions = run(SDK / 'aapt.exe', 'dump', 'permissions', apk)
    assert "name='com.pchanger.measure'" in badging
    assert "targetSdkVersion:'35'" in badging
    assert 'uses-permission:' not in permissions
    (WORK / 'BUILD.json').write_text(json.dumps(dict(
        apk=str(apk), sha256=hashlib.sha256(apk.read_bytes()).hexdigest(),
        sourceHashes={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in SOURCE.iterdir() if p.is_file()},
        targetSdk=35, debuggable=True, permissions=[], signatureVerification=verified,
        badging=badging, permissionDump=permissions), indent=2), encoding='utf-8')
    print(apk)


if __name__ == '__main__':
    main()
