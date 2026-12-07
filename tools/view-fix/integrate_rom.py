"""Integrate the verified services patch into the existing ZIP32 ROM overlay."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import zipfile
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
BUNDLE = ROOT / 'OtisTX-S9-EXP1'
ROM = BUNDLE / 'BoCai/RomInstall/OtisTX.zip'
ENTRY = 'otistx-port/payload/system/framework/services.jar'


def file_sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def main():
    report = json.loads((HERE / 'dist/ROM-BUILD.json').read_text())
    payload = (HERE / 'work/services.view.jar').read_bytes()
    assert hashlib.sha256(payload).hexdigest() == report['patchedServicesSha256']
    old_hash = file_sha(ROM)
    backup = HERE / 'work' / ('OtisTX-before-view-' + old_hash[:16] + '.zip')
    if not backup.exists():
        shutil.copy2(ROM, backup)
    assert file_sha(backup) == old_hash
    staged = ROM.with_name('OtisTX.view-building.zip')
    with zipfile.ZipFile(ROM) as old:
        assert hashlib.sha256(old.read(ENTRY)).hexdigest() == report['baselineServicesSha256']
        checksums = old.read('otistx-port/SHA256SUMS').decode()
        line = report['baselineServicesSha256'] + '  payload/system/framework/services.jar'
        assert checksums.count(line) == 1
        checksums = checksums.replace(line, report['patchedServicesSha256'] + '  payload/system/framework/services.jar')
        replacement = {ENTRY: payload, 'otistx-port/SHA256SUMS': checksums.encode()}
        with zipfile.ZipFile(staged, 'w', allowZip64=False) as new:
            for info in old.infolist():
                if info.filename in replacement:
                    new.writestr(info, replacement[info.filename])
                else:
                    with old.open(info) as source, new.open(info, 'w') as dest:
                        shutil.copyfileobj(source, dest, 4 * 1024 * 1024)
    changed = []
    with zipfile.ZipFile(backup) as old, zipfile.ZipFile(staged) as new:
        assert new.testzip() is None
        assert old.namelist() == new.namelist()
        assert all(not entry.flag_bits & 8 and entry.file_size < 0xffffffff for entry in new.infolist())
        for info in old.infolist():
            other = new.getinfo(info.filename)
            if (info.CRC, info.file_size) != (other.CRC, other.file_size):
                changed.append(info.filename)
        assert set(changed) == set(replacement), changed
        assert hashlib.sha256(new.read(ENTRY)).hexdigest() == report['patchedServicesSha256']
        # Check every manifest payload, not just services.jar.
        for line in new.read('otistx-port/SHA256SUMS').decode().splitlines():
            digest, name = line.split(None, 1)
            assert hashlib.sha256(new.read('otistx-port/' + name.strip())).hexdigest() == digest
    new_hash = file_sha(staged)
    os.replace(staged, ROM)
    sidecar = ROM.with_name(ROM.name + '.sha256')
    sidecar.write_text(new_hash + '  OtisTX.zip\n', encoding='ascii')
    installer = BUNDLE / 'BoCai/Install-OtisTX.ps1'
    source = installer.read_text(encoding='utf-8-sig')
    needle = "$ExpectedRomHash = '" + old_hash + "'"
    assert source.count(needle) == 1
    installer_backup = HERE / 'work/Install-OtisTX.before-view.ps1'
    if not installer_backup.exists():
        shutil.copy2(installer, installer_backup)
    installer.write_text(source.replace(needle, "$ExpectedRomHash = '" + new_hash + "'"), encoding='utf-8-sig', newline='\r\n')
    integration = {'previousRomSha256': old_hash, 'romSha256': new_hash,
                   'servicesSha256': report['patchedServicesSha256'], 'changedEntries': changed,
                   'zipCrcPassed': True, 'zip32Passed': True, 'allOverlayChecksumsPassed': True,
                   'baselineBackup': str(backup), 'updatedUtc': datetime.now(timezone.utc).isoformat()}
    build_path = BUNDLE / 'BUILD-REPORT.json'
    build = json.loads(build_path.read_text(encoding='utf-8-sig'))
    build['romSha256'] = new_hash
    build['viewPatch'] = integration
    build_path.write_text(json.dumps(build, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    bundle_sums = BUNDLE / 'ROM-SHA256SUMS.json'
    sums = json.loads(bundle_sums.read_text(encoding='utf-8-sig'))
    sums['rom_sha256'] = new_hash
    for entry in sums['files']:
        p = BUNDLE / entry['path']
        if p.exists():
            entry['sha256'] = file_sha(p)
            for field in ['bytes', 'size']:
                if field in entry:
                    entry[field] = p.stat().st_size
    bundle_sums.write_text(json.dumps(sums, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    root_sums = ROOT / 'SHA256SUMS.json'
    sums = json.loads(root_sums.read_text(encoding='utf-8-sig'))
    sums['integratedRomSha256'] = new_hash
    sums['pcJarSha256'] = file_sha(ROOT / 'data/app/OtisTX-changer.jar')
    for entry in sums['files']:
        p = ROOT / entry['path']
        if p.exists() and (entry['path'].replace('\\', '/').startswith('OtisTX-S9-EXP1/')
                           or entry['path'].replace('\\', '/') == 'data/app/OtisTX-changer.jar'):
            entry['sha256'] = file_sha(p)
            for field in ['bytes', 'size']:
                if field in entry:
                    entry[field] = p.stat().st_size
    root_sums.write_text(json.dumps(sums, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (HERE / 'dist/ROM-INTEGRATION.json').write_text(json.dumps(integration, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(integration, indent=2), flush=True)


if __name__ == '__main__':
    main()
