"""Exercise actual, read-only installer checks against an extracted release."""
from pathlib import Path
import json
import subprocess
import sys
import os
import shutil

ROOT = Path(__file__).resolve().parent.parent


def verify(bundle, expected=None):
    shell = os.environ.get('OTISTX_POWERSHELL') or shutil.which('pwsh') or 'powershell.exe'
    env = os.environ.copy()
    env.pop('PSModulePath', None)
    result = subprocess.run([shell, '-NoProfile', '-ExecutionPolicy', 'Bypass',
                             '-File', str(ROOT / 'tools/Test-InstallerBundle.ps1'),
                             '-BundleRoot', str(bundle)], capture_output=True, text=True,
                            errors='replace', env=env)
    output = result.stdout + result.stderr
    if expected is None:
        assert result.returncode == 0, output
    else:
        assert result.returncode != 0 and expected in output, output


def main():
    bundle = Path(sys.argv[1]).resolve()
    path = bundle / 'ROM-SHA256SUMS.json'
    original = path.read_bytes()
    old = bundle / 'SHA256SUMS.json'
    assert not old.exists(), 'Regression tests require the new, clean bundle'
    manifest = json.loads(original.decode('utf-8-sig'))
    assert not (bundle / 'apk').exists()
    try:
        # A legacy tool manifest cannot interfere with ROM verification.
        old.write_text(json.dumps({'files': [{'path': 'apk/missing.xapk', 'bytes': 1,
                                             'sha256': '0' * 64}]}), encoding='utf-8')
        verify(bundle)
        print('PASS: ROM verification works without APKs and ignores the old tool manifest.', flush=True)
        path.write_bytes(old.read_bytes())
        verify(bundle, 'Invalid ROM manifest.')
        broken = json.loads(original.decode('utf-8-sig'))
        broken['files'][0]['bytes'] = broken['files'][0].pop('size')
        path.write_text(json.dumps(broken), encoding='utf-8')
        verify(bundle, 'missing size field')
        for name, message in [('BoCai/adb/adb.exe', 'Missing file:'),
                              ('BoCai/RomInstall/OtisTX.zip.sha256', 'Checksum mismatch:')]:
            broken = json.loads(original.decode('utf-8-sig'))
            broken['files'].sort(key=lambda entry: entry['path'] != name)
            path.write_text(json.dumps(broken), encoding='utf-8')
            target = bundle / name
            if message == 'Missing file:':
                renamed = target.with_name(target.name + '.test-hidden')
                assert not renamed.exists()
                target.rename(renamed)
                try:
                    verify(bundle, message)
                finally:
                    renamed.rename(target)
            else:
                data = target.read_bytes()
                target.write_bytes(b'X' + data[1:])
                try:
                    verify(bundle, message)
                finally:
                    target.write_bytes(data)
        print('PASS: wrong manifest, legacy size schema, missing ADB and altered file rejected.', flush=True)
    finally:
        path.write_bytes(original)
        if old.exists():
            old.unlink()  # Only the temporary legacy manifest created above.


if __name__ == '__main__':
    main()
