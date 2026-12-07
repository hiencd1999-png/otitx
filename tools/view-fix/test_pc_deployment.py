"""Exercise staging/atomic deployment/backup and wrong-baseline rejection in an isolated tree."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import uuid

HERE = Path(__file__).resolve().parent
root = HERE / 'work' / ('pc-deployment-test-' + uuid.uuid4().hex[:8])
tool = root / 'tools/view-fix'
dist = tool / 'dist'
app = root / 'data/app/OtisTX-changer.jar'
dist.mkdir(parents=True)
app.parent.mkdir(parents=True)
original = b'original-jar-test-content'
patched = b'patched-jar-test-content'
sha = lambda data: hashlib.sha256(data).hexdigest()
shutil.copy2(HERE / 'Apply-PcPatch.ps1', tool / 'Apply-PcPatch.ps1')
app.write_bytes(original)
(dist / 'OtisTX-changer-view.jar').write_bytes(patched)
(dist / 'PC-BUILD.json').write_text(json.dumps({'sourceSha256': sha(original), 'jarSha256': sha(patched)}))
(root / 'SHA256SUMS.json').write_text(json.dumps({'pcJarSha256': sha(original), 'files': [
    {'path': 'data/app/OtisTX-changer.jar', 'bytes': len(original), 'sha256': sha(original)}]}))


def run(*args):
    return subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                           str(tool / 'Apply-PcPatch.ps1'), *args], capture_output=True, text=True)


result = run('-Stage')
assert result.returncode == 0, result.stderr
assert app.read_bytes() == original
result = run('-ApplyPending')
assert result.returncode == 0, result.stderr
assert app.read_bytes() == patched
assert (app.parent / ('backups/view-' + sha(original) + '.jar')).read_bytes() == original
sums = json.loads((root / 'SHA256SUMS.json').read_text(encoding='utf-8-sig'))
assert sums['pcJarSha256'] == sha(patched) and sums['files'][0]['sha256'] == sha(patched)
assert not (app.parent / 'view-pending.json').exists()
app.write_bytes(b'unexpected-new-version')
result = run('-Stage')
assert result.returncode != 0
assert app.read_bytes() == b'unexpected-new-version'
report = {'passed': True, 'stageLeavesLiveJarUntouched': True, 'atomicReplacementVerified': True,
          'rollbackBackupVerified': True, 'hashMetadataUpdated': True, 'wrongBaselineRejected': True,
          'testRoot': str(root)}
(HERE / 'dist/PC-DEPLOYMENT-TESTS.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
print(json.dumps(report, indent=2))
