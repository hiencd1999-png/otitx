from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import tempfile
import os

HERE = Path(__file__).resolve().parent
sha = lambda data: hashlib.sha256(data).hexdigest()


def main():
    (HERE / 'work').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=HERE / 'work', prefix='apply-test-') as directory:
        root = Path(directory)
        script = root / 'tools/rom-properties-fix/Apply-Patch.ps1'
        script.parent.mkdir(parents=True)
        shutil.copy2(HERE / 'Apply-Patch.ps1', script)
        shutil.copy2(HERE.parent / 'RuntimePaths.ps1', root / 'tools/RuntimePaths.ps1')
        app = root / 'data/app/OtisTX-changer.jar'
        app.parent.mkdir(parents=True)
        old, new = b'original jar fixture', b'new jar fixture'
        app.write_bytes(old)
        pending = app.with_name('OtisTX-changer-properties.pending.jar')
        pending.write_bytes(b'corrupt fixture')
        record = app.with_name('properties-pending.json')
        record.write_text(json.dumps(dict(sourceSha256=sha(old), jarSha256=sha(new))))
        manifest = root / 'SHA256SUMS.json'
        manifest.write_text(json.dumps(dict(pcJarSha256=sha(old), files=[dict(path='data/app/OtisTX-changer.jar', bytes=len(old), sha256=sha(old))])))
        command = [shutil.which('pwsh') or 'powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script), '-ApplyPending']
        result = subprocess.run(command, capture_output=True, timeout=30)
        assert result.returncode != 0 and app.read_bytes() == old and record.exists()
        pending.write_bytes(new)
        result = subprocess.run(command, capture_output=True, timeout=30)
        assert result.returncode == 0, result.stderr
        assert app.read_bytes() == new and not record.exists()
        assert (app.parent / ('backups/rom-properties-' + sha(old) + '.jar')).read_bytes() == old
        sums = json.loads(manifest.read_text(encoding='utf-8-sig'))
        assert sums['pcJarSha256'] == sha(new) and sums['files'][0]['bytes'] == len(new)
        assert subprocess.run(command, capture_output=True, timeout=30).returncode == 0
    print('PASS: updater rejects corrupt staged JAR, preserves original, installs verified artifact, retains backup, updates manifest and safely repeats')


if __name__ == '__main__':
    main()
