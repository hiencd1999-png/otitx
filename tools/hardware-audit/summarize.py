"""Summarize the measured ASUS/Exynos case; never edits a device."""
from pathlib import Path
import argparse
import hashlib
import json
import re


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def read_text(path):
    return path.read_text(encoding='utf-8-sig')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--collector', type=Path, required=True)
    parser.add_argument('--shell-audit', type=Path, required=True)
    args = parser.parse_args()
    folder = args.shell_audit.resolve()
    collector = args.collector.resolve()
    metadata = read_json(collector / 'metadata.json')
    shell_metadata = read_json(folder / 'metadata.json')
    assert metadata['serial'] == shell_metadata['serial'], 'Different devices; refusing comparison'
    assert metadata['probeStatus'] == 'complete' and metadata['appSamples'] == 2, 'Incomplete API observation'
    samples = [read_json(collector / f'app-{i}.json') for i in (1, 2)]
    app = samples[-1]
    assert app['build'].get('MODEL') == 'ASUS_AI2201_C', 'This report template covers the ASUS AI2201 case only'
    assert metadata['cleanupStatus'] == 'removed', 'Probe cleanup must be confirmed before reporting completion'
    assert 'Total 29 h/w sensors' in read_text(folder / 'sensors.txt'), 'Sensor evidence differs from this case'
    assert 'camera.exynos9810.so' in read_text(folder / 'hal.txt'), 'Expected camera HAL evidence is missing'
    assert 'samsung.android.' in read_text(folder / 'camera.txt'), 'Expected camera vendor-tag evidence is missing'
    props = dict(line.split('=', 1) for line in read_text(folder / 'properties.txt').splitlines() if '=' in line)
    gpu = app.get('gpu', {})
    extensions = gpu.get('GLES20_extensions', '').split()
    mali_extensions = sorted(set(extensions) & {'GL_ARM_mali_shader_binary', 'GL_ARM_mali_program_binary'})
    sf = re.search(r'^GLES: (.+)$', read_text(folder / 'gpu.txt'), re.M)
    kernel = re.search(r'^Linux localhost (\S+)', read_text(folder / 'cpu.txt'), re.M)
    app_cpu = app.get('hardware', {}).get('cpuInfo', '')
    shell_cpu = read_text(folder / 'cpu.txt')
    parts = lambda text: sorted(set(re.findall(r'^CPU part\s*:\s*(\S+)', text, re.M)))
    fields = ('BOARD', 'HARDWARE', 'SOC_MODEL', 'SOC_MANUFACTURER')
    stable = all(sample['build'].get(key) == app['build'].get(key) for sample in samples for key in fields)
    stable = stable and all(sample['gpu'].get('GLES20_renderer') == gpu.get('GLES20_renderer') for sample in samples)
    result = {
        'scope': 'Two app samples plus read-only shell/service observations; no native in-app syscall or attestation measurement',
        'collector': str(collector), 'shellAudit': str(folder),
        'capturedVietnam': metadata['capturedVietnam'], 'appMetadataStableAcrossTwoSamples': stable,
        'shellPropertiesStableDuringAudit': shell_metadata['propertiesStable'],
        'probeCleanup': metadata['cleanupStatus'],
        'appBuild': {key: app['build'].get(key) for key in ('MODEL', *fields)},
        'shellHardware': {key: props.get(key) for key in ('ro.board.platform', 'ro.product.board', 'ro.hardware', 'ro.boot.hardware', 'ro.soc.manufacturer')},
        'appGpuRenderer': gpu.get('GLES20_renderer'), 'surfaceFlingerGles': sf.group(1).strip() if sf else None,
        'appMaliExtensions': mali_extensions,
        'appCpuPartsFromJavaFileRead': parts(app_cpu), 'shellCpuParts': parts(shell_cpu),
        'appJavaKernelRelease': app.get('runtime', {}).get('uname', {}).get('release'),
        'shellKernelRelease': kernel.group(1) if kernel else None,
        'appCameraPixelArrays': [camera.get('SENSOR_INFO_PIXEL_ARRAY_SIZE') for camera in app.get('cameras', [])],
        'simState': app.get('telephony', {}).get('getSimState'),
        'nativeCpuExecutionVerified': False, 'verifiedBootAttested': False,
        'globalHardwareConsistency': 'CONTRADICTORY' if sf and mali_extensions and 'Adreno' in gpu.get('GLES20_renderer', '') else 'UNVERIFIED',
    }
    (folder / 'FINDINGS.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    rows = [
        ('Board / hardware', f"{app['build'].get('BOARD')} / {app['build'].get('HARDWARE')}", f"{props.get('ro.product.board')} / {props.get('ro.hardware')}"),
        ('Hãng SoC', app['build'].get('SOC_MANUFACTURER'), props.get('ro.soc.manufacturer')),
        ('GPU', gpu.get('GLES20_renderer'), result['surfaceFlingerGles']),
        ('Kernel release', result['appJavaKernelRelease'], result['shellKernelRelease']),
        ('CPU part', ', '.join(parts(app_cpu)), ', '.join(parts(shell_cpu))),
    ]
    table = '\n'.join('| ' + ' | '.join(str(value).replace('|', '\\|') for value in row) + ' |' for row in rows)
    report = f'''# Đối chiếu profile ASUS với các lớp phần cứng

Đo ngày {metadata['capturedVietnam']}. Kết quả: **metadata được mô phỏng ở một số API; chưa nhất quán với kernel/driver/HAL**. Hai mẫu app có Build/GPU ổn định: {stable}. Các property được chọn không đổi trước/sau lượt shell: {shell_metadata['propertiesStable']}.

| Lớp | App kiểm tra đọc được | ADB / dịch vụ hệ thống đọc được |
| --- | --- | --- |
{table}

## Mâu thuẫn ngay trong app

`GLES20_renderer` là `{gpu.get('GLES20_renderer')}`, nhưng cùng phép đo trả về `{', '.join(mali_extensions)}`. Thay tên GPU chưa đồng bộ extension/capability của driver. Shell SurfaceFlinger cũng báo Mali-G72. Đây là bằng chứng cụ thể hơn việc chỉ thấy một property mang tên Samsung.

`Build.SOC_MANUFACTURER` và property đọc trong app đã là Qualcomm. `getprop ro.soc.manufacturer` trong shell vẫn là asus: mapper của app và bộ property toàn hệ thống đang cho hai kết quả khác nhau. ROG Phone 6 dùng Snapdragon của Qualcomm; tên OEM không thay cho hãng SoC. [Nguồn Qualcomm](https://www.qualcomm.com/smartphones/device-finder/asus-rog-phone-6).

## Sensors, camera và telephony

Sensor service liệt kê 29 h/w sensors, gồm LSM6DSL, TMD4906 và các sensor/type Samsung. Trong app, một số tên Samsung được rút gọn và vendor đổi thành unknown; các sensor STM/AMS và thông số vẫn được đọc lại. Việc sửa tên không xác nhận bộ cảm biến tương ứng với ASUS.

Camera service có 3 thiết bị, module `camera.exynos9810.so` và vendor tag `samsung.android.*`. App đọc các pixel array {', '.join(result['appCameraPixelArrays'])}. Chưa đối chiếu đầy đủ toàn bộ camera với đúng firmware ASUS; số camera riêng lẻ không đủ để xác nhận model.

RIL property vẫn là `{props.get('gsm.version.ril-impl')}`; VINTF có các interface `vendor.samsung.hardware.radio*`. App báo SIM state {result['simState']} (ABSENT). Lượt đo này không kiểm tra đăng ký mạng, cuộc gọi, baseband hoặc khả năng thực thi modem của Qualcomm.

## Các khóa HAL và trạng thái bảo mật

`ro.hardware`, `ro.product.board`, `ro.board.platform` và `ro.hardware.<module>` có thể tham gia chọn module HAL. Đổi đồng loạt chúng sang tên khác có thể làm hệ thống chọn thư viện không tồn tại hoặc không tương thích. Nguồn AOSP thể hiện trực tiếp danh sách variant và cách tìm file HAL: [hardware.c](https://android.googlesource.com/platform/hardware/libhardware/+/34ec83bae036e3213a8d7e712450d876e6c2005a/hardware.c).

`green`, `locked`, `enforcing` và warranty bit trong getprop chỉ là các giá trị quan sát được ở lớp đó. `getenforce` cũng trả Enforcing trong lượt shell; chưa có attestation RootOfTrust để chứng minh bootloader/Verified Boot thật. `ro.boot.wb.snapQB` vẫn là `{props.get('ro.boot.wb.snapQB')}`. Không quy nhóm property này thành chứng nhận an toàn. [AOSP key/ID attestation](https://source.android.com/docs/security/features/keystore/attestation).

## Giới hạn phép đo và bằng chứng

CPU trong app được đọc qua Java/libcore; `Os.uname` cũng thuộc API có thể bị hook. Chưa đo native syscall hoặc đặc tính thực thi CPU trong tiến trình app. Một số file sysfs/build.prop bị từ chối quyền; không coi dữ liệu thiếu là đã xác minh. Xem command-index và stderr trong báo cáo gốc.

Không chạy Change, format, reboot, sửa driver hoặc sửa property trong lượt kiểm tra. APK kiểm tra không có quyền Internet, được cài tạm cho hai mẫu và đã gỡ: `{metadata['cleanupStatus']}`. JAR/ROM/ZIP phát hành không được thay đổi ở lượt chẩn đoán này.

- [Tóm tắt có cấu trúc](FINDINGS.json)
- [Property shell](properties.txt), [CPU/kernel shell](cpu.txt), [SurfaceFlinger](gpu.txt)
- [Sensors](sensors.txt), [camera](camera.txt), [HAL/VINTF](hal.txt), [identity được lưu](identity.txt)
- App sample và báo cáo đầy đủ: `{collector}`.

Nếu cần sự nhất quán với phần cứng thực, profile phải tham chiếu nền Exynos/Mali đang chạy. Profile ASUS hiện chỉ mô phỏng một phần dữ liệu nhìn thấy qua app; thay thêm chuỗi getprop không biến kernel, GPU, camera hay modem thành phần cứng ASUS.
'''
    (folder / 'FINDINGS.md').write_text(report, encoding='utf-8')
    evidence = [*folder.glob('*.txt'), folder / 'FINDINGS.json', folder / 'FINDINGS.md', collector / 'app-1.json', collector / 'app-2.json', collector / 'metadata.json']
    hashes = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in evidence}
    (folder / 'evidence-hashes.json').write_text(json.dumps(hashes, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'report': str(folder / 'FINDINGS.md'), 'globalHardwareConsistency': result['globalHardwareConsistency'], 'probeCleanup': metadata['cleanupStatus']}, indent=2))


if __name__ == '__main__':
    main()
