"""Build and verify separate tool/ROM ZIPs without personal state."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import os
import re
import shutil
import subprocess
import uuid
import zipfile
import argparse
from textwrap import dedent
import sys
from build_support import java_bin
from release_support import release_plan
from runtime_support import runtime_root

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'release'
JAVA = None
SERVICES = '92518a063045940ef1d6ae375e371578617ea602f241a19dd234da35013d721c'
ROM_REL = Path('BoCai/RomInstall/OtisTX.zip')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def copy_file(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def copy_tree(source, target):
    assert source.is_dir(), source
    for file in sorted(source.rglob('*')):
        if file.is_file() and '__pycache__' not in file.parts:
            copy_file(file, target / file.relative_to(source))


def inventory(folder, exclude=()):
    return [dict(path=p.relative_to(folder).as_posix(), size=p.stat().st_size, sha256=sha(p))
            for p in sorted(folder.rglob('*'))
            if p.is_file() and p.relative_to(folder).as_posix() not in exclude]


def run(*args):
    env = os.environ.copy()
    if Path(str(args[0])).name.lower() in ('powershell.exe', 'pwsh.exe'):
        env.pop('PSModulePath', None)
    result = subprocess.run(list(map(str, args)), capture_output=True, text=True,
                            encoding='utf-8', errors='replace', env=env)
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    print(result.stdout.strip() or result.stderr.strip(), flush=True)


def ps(script, *args):
    shell = os.environ.get('OTISTX_POWERSHELL') or shutil.which('pwsh') or 'powershell.exe'
    run(shell, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', script, *args)


def verify_tool(tool, expected_jar):
    assert sha(tool / 'data/app/OtisTX-changer.jar') == expected_jar
    ps(tool / 'tools/Start-OtisTX-changer.ps1', '-VerifyOnly')
    run(tool / 'runtime/java/bin/java.exe', '-version')
    for relative in ['data/app/OtisTX-changer.jar', 'tools/device-info/Device-Research-Probe.apk']:
        with zipfile.ZipFile(tool / relative) as archive:
            assert archive.testzip() is None, relative
    with zipfile.ZipFile(tool / 'data/app/OtisTX-changer.jar') as jar:
        assert b'Implementation-Version: 1.1' in jar.read('META-INF/MANIFEST.MF')
        for name in ['OriginalLauncher', 'BackupOutput', 'RecoveryTransaction', 'ViewProcess', 'UiTasks']:
            assert f'com/example/fxproject/ext/{name}.class' in jar.namelist(), name


def make_zip(folder, manifest_name, destination):
    manifest = json.loads((folder / manifest_name).read_text('utf-8-sig'))
    files = sorted(p for p in folder.rglob('*') if p.is_file())
    planned = {folder.name + '/' + p.relative_to(folder).as_posix() for p in files}
    print(f'Creating {destination.name}: {len(files)} files', flush=True)
    building = destination.with_suffix('.building.zip')
    with zipfile.ZipFile(building, 'x', zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as archive:
        for directory in sorted(p for p in folder.rglob('*') if p.is_dir() and not any(p.iterdir())):
            archive.writestr(folder.name + '/' + directory.relative_to(folder).as_posix() + '/', '')
        for file in files:
            method = zipfile.ZIP_STORED if file.suffix.lower() in ('.zip', '.xapk', '.apk', '.jar', '.png') else zipfile.ZIP_DEFLATED
            archive.write(file, folder.name + '/' + file.relative_to(folder).as_posix(), compress_type=method)
    print(f'Checking CRC, inventory and every SHA-256: {destination.name}', flush=True)
    with zipfile.ZipFile(building) as archive:
        packed = [i.filename for i in archive.infolist() if not i.is_dir()]
        assert len(packed) == len(set(packed)) and set(packed) == planned
        assert archive.testzip() is None
        for entry in manifest['files']:
            name = folder.name + '/' + entry['path']
            assert archive.getinfo(name).file_size == entry['size'], name
            with archive.open(name) as stream:
                assert hashlib.file_digest(stream, 'sha256').hexdigest() == entry['sha256'], name
        assert archive.read(folder.name + '/' + manifest_name) == (folder / manifest_name).read_bytes()
    os.replace(building, destination)
    digest = sha(destination)
    destination.with_suffix('.zip.sha256').write_text(digest + '  ' + destination.name + '\n', encoding='ascii')
    return dict(zip=destination.name, bytes=destination.stat().st_size, sha256=digest,
                fileCount=len(files), zipCrcPassed=True, allZipFileHashesVerified=True)


def main():
    global JAVA
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--keep-staging', action='store_true', help='Keep temporary release trees for debugging')
    parser.add_argument('--plan', action='store_true', help='Validate exact inputs without creating a release')
    parser.add_argument('--root', type=Path, default=runtime_root(ROOT), help='External local runtime and ROM input root')
    args = parser.parse_args()
    input_root = args.root.resolve()
    plan = release_plan(input_root, ROOT / 'release-inputs.json', code_root=ROOT)
    if args.plan:
        print(json.dumps({group: [name for name, _ in entries] for group, entries in plan.items()}, ensure_ascii=False, indent=2))
        return
    JAVA = java_bin().parent
    OUT.mkdir(exist_ok=True)
    stage = OUT / ('_split-build-' + uuid.uuid4().hex[:8])
    stage.mkdir(exist_ok=False)
    try:
        tool = stage / 'OtisTX-changer-1.1-Tool'
        bundle = stage / 'OtisTX-S9-EXP1'
        sums = json.loads((input_root / 'SHA256SUMS.json').read_text('utf-8-sig'))
        jar_hash = sha(input_root / 'data/app/OtisTX-changer.jar')
        rom_hash = sha(ROOT / 'OtisTX-S9-EXP1' / ROM_REL)
        assert jar_hash == sums['pcJarSha256'], 'Runtime JAR differs from manifest'
        assert rom_hash == sums['integratedRomSha256'], 'ROM differs from manifest'
        for relative in ['data/app/view-pending.json', 'data/app/properties-pending.json']:
            assert not (input_root / relative).exists(), f'Apply pending update before packaging: {relative}'
        for relative, source in plan['toolFiles']:
            # Ship current launcher/collector sources, and locked runtime inputs.
            if relative.startswith('tools/') or relative in ('Mo-OtisTX-changer.cmd', 'Thu-Thap-Thong-Tin-May.bat'):
                source = ROOT / relative
            copy_file(source, tool / relative)
        for name, text in [('packageAppBackup', ''), ('packageUninstall', ''),
                           ('packageWipe', 'com.shopee.vn\r\n'), ('update', '')]:
            (tool / 'data/info' / name).write_bytes(text.encode('utf-8'))
        for relative in ['data/tmp', 'data/extended/logs', 'data/extended/contacts', 'backup/new', 'backup/remove']:
            (tool / relative).mkdir(parents=True, exist_ok=True)
        print('Copying bundled Java runtime', flush=True)
        copy_tree(JAVA, tool / 'runtime/java')
        (tool / 'runtime/java/lib/src.zip').unlink(missing_ok=True)
        expected_path = tool / 'tools/device-info/expected-build.json'
        expected = json.loads(expected_path.read_text('utf-8-sig'))
        for item in expected['components']:
            if item['path'] == '/system/framework/services.jar':
                item['sha256'] = SERVICES
        write_json(expected_path, expected)
        (tool / 'README-OtisTX-changer.md').write_text(dedent('''# OtisTX changer 1.1 — Tool riêng

    Giải nén toàn bộ ZIP vào thư mục mới trên Windows 64-bit, mở **Mo-OtisTX-changer.cmd**. Java đã đi kèm. Không chạy từ cửa sổ xem ZIP.

    Gói gồm tool hiện tại, Java, ADB, thư viện, View, APK/XAPK gốc và **Thu-Thap-Thong-Tin-May.bat**. Các bản sửa đã tích hợp trong JAR. Giữ nguyên cấu trúc thư mục.

    Bộ cài ROM phát hành riêng trong **OtisTX-S9-EXP1-ROM-Setup.zip**. Đọc README-CAI-DAT.md trong gói ROM trước khi cài. Tool dùng với ROM Extended tương thích.

    Không chứa cookie, Wi-Fi đã lưu, link cá nhân, lịch sử, báo cáo máy hoặc backup cá nhân. Các thư mục backup/log trống được tạo sẵn. Dữ liệu làm việc gốc được giữ trong dự án.

    SHA256SUMS.json ghi kích thước và SHA-256 của mọi file đi kèm. Checksum toàn ZIP nằm cạnh ZIP. Kiểm tra đóng gói chỉ thực hiện trên PC, không chạy Change, cài ROM hoặc format điện thoại.
    '''.replace('\n    ', '\n')), encoding='utf-8-sig')
        for relative, source in plan['romFiles']:
            rel = Path(relative).relative_to('OtisTX-S9-EXP1')
            copy_file(source, bundle / rel)
        (bundle / 'BoCai/Logs').mkdir(parents=True, exist_ok=True)
        readme = bundle / 'README-CAI-DAT.md'
        text = readme.read_text('utf-8-sig').replace('`SHA256SUMS.json` ở thư mục tool là danh sách cho toàn bộ gói.',
            'Gói ROM này độc lập với tool và có ADB đi kèm. Tool phát hành riêng trong `OtisTX-changer-1.1-Tool.zip`.')
        readme.write_text(text, encoding='utf-8-sig')
        write_json(bundle / 'ROM-SHA256SUMS.json', dict(bundleType='OtisTX-ROM', schemaVersion=1,
                   rom_sha256=rom_hash, singleEntryPoint='CaiDatSach.bat',
                   files=inventory(bundle, ('ROM-SHA256SUMS.json',))))
        with zipfile.ZipFile(bundle / ROM_REL) as archive:
            assert archive.testzip() is None
            assert hashlib.sha256(archive.read('otistx-port/payload/system/framework/services.jar')).hexdigest() == SERVICES
            for line in archive.read('otistx-port/SHA256SUMS').decode().splitlines():
                if not line.strip():
                    continue
                digest, name = line.split(maxsplit=1)
                assert hashlib.sha256(archive.read('otistx-port/' + name.lstrip('*'))).hexdigest() == digest, name
        verify_tool(tool, jar_hash)
        ps(ROOT / 'tools/Test-InstallerBundle.ps1', '-BundleRoot', bundle)
        tool_files = inventory(tool)
        forbidden = {'wifi', 'history', 'reports', 'backups', 'shopee-apk-cache', '__pycache__'}
        for item in tool_files:
            rel = Path(item['path'])
            assert not forbidden.intersection(rel.parts), rel
            assert rel.name.lower() not in ('cookies.txt', 'android_info.txt', 'shopee-link.txt')
            assert not re.search(r'\.log(?:\.|$)', rel.name, re.I), rel
        assert not (tool / 'OtisTX-S9-EXP1').exists() and not (bundle / 'apk').exists()
        write_json(tool / 'SHA256SUMS.json', dict(distribution='OtisTX changer tool only', version='1.1',
                   pcJarSha256=jar_hash, bundledJava=True, files=tool_files))
        artifacts = [make_zip(tool, 'SHA256SUMS.json', OUT / 'OtisTX-changer-1.1-Tool.zip'),
                     make_zip(bundle, 'ROM-SHA256SUMS.json', OUT / 'OtisTX-S9-EXP1-ROM-Setup.zip')]
        extracted = stage / 'extracted verification'
        for artifact in artifacts:
            with zipfile.ZipFile(OUT / artifact['zip']) as archive:
                archive.extractall(extracted)
        verify_tool(extracted / tool.name, jar_hash)
        ps(ROOT / 'tools/Test-InstallerBundle.ps1', '-BundleRoot', extracted / bundle.name)
        run(sys.executable, ROOT / 'tools/test-installer-manifest.py', extracted / bundle.name)
        report = dict(version='1.1', createdUtc=datetime.now(timezone.utc).isoformat(), separatePackages=True,
                      artifacts=artifacts, pcJarSha256=jar_hash, romSha256=rom_hash,
                      bundledJavaVerified=True, launcherVerified=True, romPayloadChecksumsPassed=True,
                      extractedPackagesVerified=True, installerRegressionChecksPassed=True,
                      personalStateExcluded=True, phoneFlashTestedThisBuild=False, stagingDirectory=str(stage))
        write_json(OUT / 'RELEASE.json', report)
        (OUT / 'README-PHAT-HANH.md').write_text(dedent('''# OtisTX — hai gói phát hành riêng

    - **OtisTX-changer-1.1-Tool.zip**: giải nén rồi mở `Mo-OtisTX-changer.cmd`. Có Java, ADB, View, thư viện và APK đi kèm.
    - **OtisTX-S9-EXP1-ROM-Setup.zip**: giải nén rồi đọc `OtisTX-S9-EXP1/README-CAI-DAT.md`, chạy `CaiDatSach.bat` khi cần cài ROM. Chỉ dành cho Galaxy S9 Exynos starlte; cài sạch xóa dữ liệu điện thoại.

    Mỗi ZIP độc lập và có manifest SHA-256 riêng. Các file `.zip.sha256` xác minh ZIP. RELEASE.json ghi kết quả kiểm tra trên PC; lượt đóng gói này không cài hoặc flash điện thoại.

    Không có cookie, Wi-Fi, lịch sử hoặc backup cá nhân trong hai ZIP.
    '''.replace('\n    ', '\n')), encoding='utf-8-sig')
        print(json.dumps(report, ensure_ascii=True, indent=2), flush=True)
    finally:
        if not args.keep_staging:
            shutil.rmtree(stage)



if __name__ == '__main__':
    main()
