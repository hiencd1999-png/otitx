"""Preview or explicitly deploy a verified PC build; never contacts a phone."""
from pathlib import Path
import argparse
import json
import os
import shutil
import subprocess
import tempfile
import zipfile
from build_support import ROOT, digest

REPORTS = {'tools/backup-fix/dist/BUILD.json', 'tools/change-fix/dist/BUILD.json',
           'tools/rom-properties-fix/dist/BUILD.json', 'tools/profile-metadata-fix/dist/BUILD.json'}


def atomic_write(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(data)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def deploy(report_path, runtime_root, apply=False):
    report_path, runtime_root = Path(report_path).resolve(), Path(runtime_root).resolve()
    if not report_path.is_relative_to(ROOT) or report_path.relative_to(ROOT).as_posix() not in REPORTS:
        raise ValueError('Choose a supported build report in this checkout.')
    report = json.loads(report_path.read_text('utf-8-sig'))
    artifact = Path(report['jarArtifact']).resolve()
    if not artifact.is_relative_to(report_path.parent) or artifact.is_symlink():
        raise ValueError('Artifact must be inside the report output directory.')
    if digest(artifact) != report['jarSha256']:
        raise ValueError('Artifact SHA-256 mismatch; runtime preserved.')
    with zipfile.ZipFile(artifact) as archive:
        if archive.testzip() is not None or len(archive.namelist()) != len(set(archive.namelist())):
            raise ValueError('Invalid artifact archive; runtime preserved.')
    app = runtime_root / 'data/app/OtisTX-changer.jar'
    manifest_path = runtime_root / 'SHA256SUMS.json'
    if not app.resolve().is_relative_to(runtime_root) or app.is_symlink() or manifest_path.is_symlink():
        raise ValueError('Refusing linked runtime files.')
    current = digest(app)
    if current not in (report['sourceSha256'], report['jarSha256']):
        raise ValueError('Runtime baseline mismatch; runtime preserved.')
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes.decode('utf-8-sig'))
    entries = [entry for entry in manifest['files'] if entry['path'].replace('\\', '/') == 'data/app/OtisTX-changer.jar']
    if len(entries) != 1:
        raise ValueError('Expected exactly one runtime JAR manifest entry.')
    result = {'artifact': str(artifact), 'target': str(app), 'sha256': report['jarSha256'], 'apply': apply}
    if not apply:
        return result
    # Read-only process check; deployment never stops a running tool.
    script = "@(Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^javaw?\\.exe$' -and $_.CommandLine -and ($_.CommandLine.Contains('-Dpchanger.root=' + $env:OTISTX_DEPLOY_ROOT) -or $_.CommandLine.Contains($env:OTISTX_DEPLOY_JAR)) }).Count"
    env = dict(os.environ, OTISTX_DEPLOY_ROOT=str(runtime_root), OTISTX_DEPLOY_JAR=str(app))
    count = subprocess.check_output(['powershell.exe', '-NoProfile', '-Command', script], text=True, env=env)
    if int(count.strip()):
        raise RuntimeError('Close OtisTX before deployment; no process was stopped.')
    if digest(app) != current:
        raise RuntimeError('Runtime changed during validation; retry with a fresh preview.')
    backups = app.parent / 'backups'
    backups.mkdir(exist_ok=True)
    backup = backups / ('deploy-' + current + '.jar')
    if backup.exists():
        if digest(backup) != current:
            raise ValueError('Rollback backup mismatch.')
    else:
        shutil.copyfile(app, backup)
        if digest(backup) != current:
            raise ValueError('Rollback backup verification failed.')
    manifest['pcJarSha256'] = report['jarSha256']
    entries[0]['sha256'] = report['jarSha256']
    for field in ('bytes', 'size'):
        if field in entries[0]:
            entries[0][field] = artifact.stat().st_size
    try:
        atomic_write(app, artifact.read_bytes())
        if digest(app) != report['jarSha256']:
            raise RuntimeError('Installed artifact verification failed.')
        atomic_write(manifest_path, (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
        updated = dict(report, deployed=True, staged=False)
        atomic_write(report_path, (json.dumps(updated, indent=2) + '\n').encode('utf-8'))
    except Exception:
        atomic_write(app, backup.read_bytes())
        atomic_write(manifest_path, manifest_bytes)
        raise
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-report', type=Path, required=True)
    parser.add_argument('--runtime-root', type=Path, required=True)
    parser.add_argument('--apply', action='store_true', help='Without this flag, only preview and verify')
    args = parser.parse_args()
    print(json.dumps(deploy(args.build_report, args.runtime_root, args.apply), indent=2))


if __name__ == '__main__':
    main()
