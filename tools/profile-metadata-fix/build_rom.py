"""Move the default wallpaper to a neutral path and update installer checks."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from runtime_support import runtime_root, archived_input
from build_support import java_bin, build_tools, runtime_libs, dependency, source_jar
from datetime import datetime, timezone
import copy
import hashlib
import json
import os
import shutil
import subprocess
import zipfile
import argparse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
SOURCE_BUNDLE = ROOT / 'OtisTX-S9-EXP1'
BUNDLE = HERE / 'dist/rom-bundle/OtisTX-S9-EXP1'
ROM = BUNDLE / 'BoCai/RomInstall/OtisTX.zip'
OLD = 'system/product/etc/otistx/wallpaper.png'
NEW = 'system/product/etc/wallpaper.png'
VISUAL = 'otistx-port/payload/system/product/etc/otistx/visual-defaults.sh'


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    global SOURCE_BUNDLE, BUNDLE, ROM
    parser = argparse.ArgumentParser(description='Build a separate ROM installer bundle; never deploy it.')
    parser.add_argument('--bundle', type=Path, default=SOURCE_BUNDLE, help='Exact pre-patch installer bundle')
    parser.add_argument('--output', type=Path, default=BUNDLE, help='Fresh directory inside this module dist/')
    args = parser.parse_args()
    SOURCE_BUNDLE, BUNDLE = args.bundle.resolve(), args.output.resolve()
    if not BUNDLE.is_relative_to((HERE / 'dist').resolve()) or BUNDLE.is_relative_to(SOURCE_BUNDLE):
        raise ValueError('Output must be inside dist and outside the input bundle.')
    ROM = BUNDLE / 'BoCai/RomInstall/OtisTX.zip'
    work, dist = HERE / 'work', HERE / 'dist'
    work.mkdir(exist_ok=True); dist.mkdir(exist_ok=True)
    if BUNDLE.exists():
        raise RuntimeError('Output bundle already exists; choose a fresh output directory before rebuilding.')
    shutil.copytree(SOURCE_BUNDLE, BUNDLE, ignore=shutil.ignore_patterns('Logs'))
    old_hash = sha(ROM)
    backup = work / ('ROM-before-wallpaper-' + old_hash[:16] + '.zip')
    if not backup.exists():
        shutil.copy2(ROM, backup)
    assert sha(backup) == old_hash
    staged = ROM.with_name('OtisTX.wallpaper-building.zip')
    with zipfile.ZipFile(backup) as old:
        assert 'otistx-port/payload/' + OLD in old.namelist() and 'otistx-port/payload/' + NEW not in old.namelist()
        visual = old.read(VISUAL).decode('utf-8')
        assert visual.count('etc/otistx/wallpaper.png') == 3
        visual = visual.replace('etc/otistx/wallpaper.png', 'etc/wallpaper.png')
        replacements = {
            'otistx-port/manifest.tsv': old.read('otistx-port/manifest.tsv').replace(OLD.encode(), NEW.encode()),
            'otistx-port/SHA256SUMS': old.read('otistx-port/SHA256SUMS').replace(OLD.encode(), NEW.encode()),
            VISUAL: visual.encode('utf-8'),
        }
        before_digest = hashlib.sha256(old.read(VISUAL)).hexdigest().encode()
        after_digest = hashlib.sha256(replacements[VISUAL]).hexdigest().encode()
        assert replacements['otistx-port/SHA256SUMS'].count(before_digest) == 1
        replacements['otistx-port/SHA256SUMS'] = replacements['otistx-port/SHA256SUMS'].replace(before_digest, after_digest)
        with zipfile.ZipFile(staged, 'w', allowZip64=False) as new:
            for info in old.infolist():
                renamed = copy.copy(info)
                if info.filename == 'otistx-port/payload/' + OLD:
                    renamed.filename = 'otistx-port/payload/' + NEW
                if info.filename in replacements:
                    new.writestr(renamed, replacements[info.filename])
                else:
                    with old.open(info) as src, new.open(renamed, 'w') as dst:
                        shutil.copyfileobj(src, dst, 4 * 1024 * 1024)
    print('ROM rewritten; checking CRC, payload hashes and wallpaper references', flush=True)
    with zipfile.ZipFile(backup) as old, zipfile.ZipFile(staged) as new:
        assert new.testzip() is None
        expected_names = [name.replace('otistx-port/payload/' + OLD, 'otistx-port/payload/' + NEW) for name in old.namelist()]
        assert new.namelist() == expected_names and len(new.namelist()) == len(set(new.namelist()))
        changed = []
        for info in old.infolist():
            target = info.filename.replace('otistx-port/payload/' + OLD, 'otistx-port/payload/' + NEW)
            current = new.getinfo(target)
            assert not current.flag_bits & 8 and current.file_size < 0xffffffff
            if (info.CRC, info.file_size) != (current.CRC, current.file_size):
                changed.append(info.filename)
        assert set(changed) == set(replacements)
        assert old.read('otistx-port/payload/' + OLD) == new.read('otistx-port/payload/' + NEW)
        count = 0
        for line in new.read('otistx-port/SHA256SUMS').decode().splitlines():
            digest, name = line.split(None, 1)
            assert hashlib.sha256(new.read('otistx-port/' + name.strip())).hexdigest() == digest
            count += 1
        for name in ('otistx-port/manifest.tsv', 'otistx-port/SHA256SUMS', VISUAL):
            assert b'etc/otistx/wallpaper.png' not in new.read(name)
        (work / 'visual-defaults.sh').write_bytes(new.read(VISUAL))
    subprocess.run([sys.executable, str(HERE / 'test_rom.py'), str(work / 'visual-defaults.sh'), str(staged)], check=True)
    new_hash = sha(staged)
    installer = BUNDLE / 'BoCai/Install-OtisTX.ps1'
    text = installer.read_text(encoding='utf-8-sig')
    needle = "$ExpectedRomHash = '" + old_hash + "'"
    assert text.count(needle) == 1 and text.count('/product/etc/otistx/wallpaper.png') == 2
    shutil.copy2(installer, work / 'Install-OtisTX.before-wallpaper.ps1')
    text = text.replace(needle, "$ExpectedRomHash = '" + new_hash + "'").replace('/product/etc/otistx/wallpaper.png', '/product/etc/wallpaper.png')
    os.replace(staged, ROM)
    ROM.with_suffix('.zip.sha256').write_text(new_hash + '  OtisTX.zip\n', encoding='ascii')
    installer.write_text(text, encoding='utf-8-sig', newline='\r\n')
    readme = BUNDLE / 'README-CAI-DAT.md'
    readme.write_text(readme.read_text(encoding='utf-8-sig').replace('/product/etc/otistx/wallpaper.png', '/product/etc/wallpaper.png'), encoding='utf-8-sig')
    report = dict(previousRomSha256=old_hash, romSha256=new_hash, oldWallpaperPath='/product/etc/otistx/wallpaper.png',
                  wallpaperPath='/product/etc/wallpaper.png', wallpaperBytesUnchanged=True,
                  wallpaperSha256='bf19a09a6a8ad232407c8d3291a2a9ffadd08270be2ee03e1007aa5092c11557',
                  changedEntries=changed, renamedPayload={'from': OLD, 'to': NEW}, payloadChecksumsVerified=count,
                  zip32Passed=True, zipCrcPassed=True, installerReferencesUpdated=True,
                  phoneFlashed=False, deployed=False, bundleArtifact=str(BUNDLE), backup=str(backup), updatedUtc=datetime.now(timezone.utc).isoformat())
    build_path = BUNDLE / 'BUILD-REPORT.json'
    build = json.loads(build_path.read_text(encoding='utf-8-sig'))
    build['romSha256'] = new_hash
    build['wallpaperPathUpdate'] = report
    write_json(build_path, build)
    sums_path = BUNDLE / 'ROM-SHA256SUMS.json'
    sums = json.loads(sums_path.read_text(encoding='utf-8-sig'))
    sums['rom_sha256'] = new_hash
    for entry in sums['files']:
        path = BUNDLE / entry['path']
        assert path.is_file()
        entry['sha256'] = sha(path)
        for field in ('size', 'bytes'):
            if field in entry: entry[field] = path.stat().st_size
    write_json(sums_path, sums)
    sums_path = ROOT / 'SHA256SUMS.json'
    sums = json.loads(sums_path.read_text(encoding='utf-8-sig'))
    sums['integratedRomSha256'] = new_hash
    for entry in sums['files']:
        relative = entry['path'].replace('\\', '/')
        if relative.startswith('OtisTX-S9-EXP1/') or relative == 'tools/rom-properties-fix/Apply-Patch.ps1':
            path = BUNDLE / Path(relative).relative_to('OtisTX-S9-EXP1') if relative.startswith('OtisTX-S9-EXP1/') else ROOT / relative
            entry['sha256'] = sha(path)
            for field in ('size', 'bytes'):
                if field in entry: entry[field] = path.stat().st_size
    write_json(dist / 'ROOT-SHA256SUMS.json', sums)
    subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(ROOT / 'tools/Test-InstallerBundle.ps1'), '-BundleRoot', str(BUNDLE)], check=True)
    write_json(dist / 'ROM-BUILD.json', report)
    print(json.dumps(report, indent=2), flush=True)


if __name__ == '__main__':
    main()
