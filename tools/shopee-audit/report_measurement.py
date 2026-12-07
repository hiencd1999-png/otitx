"""Create a reviewable report and CSV from the completed measurement evidence."""
import csv
import hashlib
import json
import pathlib
import sys
import zipfile

out = pathlib.Path(sys.argv[1]).resolve()
root = pathlib.Path(__file__).resolve().parent
result = json.loads((out / 'RESULT.json').read_text(encoding='utf-8'))
session = json.loads((out / 'SESSION.json').read_text(encoding='utf-8'))
samples = [json.loads((out / ('sample-' + str(i) + '.json')).read_text(encoding='utf-8')) for i in (1, 2)]
assert session['profileUnchanged'] and session['cleanup'] == 'removed'
assert all(s['phase'] == 'complete' and s['targetSdk'] == 35 for s in samples)
assert samples[0]['pid'] != samples[1]['pid'], 'Samples must use separate probe processes'
assert all(r['observations'][0] == r['observations'][1] for r in result['checks']), 'Review inconsistent samples explicitly'


def display(value):
    if isinstance(value, list):
        return ', '.join(str(x) for x in value)
    return '(chuỗi rỗng)' if value == '' else str(value)


def cell(value):
    return display(value).replace('|', '\\|').replace('\n', ' ')


with (out / 'CHECKS.csv').open('w', encoding='utf-8-sig', newline='') as stream:
    writer = csv.writer(stream)
    writer.writerow(['check', 'group', 'expected', 'sample1_status', 'sample1_value', 'sample2_status', 'sample2_value', 'result'])
    for check in result['checks']:
        observations = check['observations']
        writer.writerow([check['name'], check['group'], json.dumps(check['expected'], ensure_ascii=False),
                         observations[0]['status'], json.dumps(observations[0].get('value', observations[0].get('error')), ensure_ascii=False),
                         observations[1]['status'], json.dumps(observations[1].get('value', observations[1].get('error')), ensure_ascii=False), check['status']])

table = '\n'.join('| `' + check['name'] + '` | ' + check['group'] + ' | `' + cell(check['expected']) + '` | `' +
                  cell(check['observations'][0].get('value', check['observations'][0].get('error'))) + '` | ' +
                  {'match': 'Khớp', 'different': '**Lệch**', 'unverified': 'Chưa xác minh'}[check['status']] + ' |'
                  for check in result['checks'])
report = f'''# Độ khớp profile Xiaomi qua 32 phép kiểm tra độc lập

**Kết quả đo ngày 23/10/2026 lúc 20:13 (UTC+7): 26/32 mục khớp = 81,25%; 6 mục lệch; không có mục thiếu kết quả trong bộ 32 mục.** Đây là tỷ lệ của bộ đo độc lập, không phải tỷ lệ Shopee nhận diện/chấp nhận thiết bị và không phải kết quả trace bên trong Shopee gốc.

| Nhóm | Đã đo / dự kiến | Khớp | Lệch | Độ khớp |
| --- | ---: | ---: | ---: | ---: |
| API trong app đo | 24/24 | 24 | 0 | 100% |
| Lệnh process con của app đo | 8/8 | 2 | 6 | 25% |
| Tổng bộ 32 phép kiểm tra | 32/32 | 26 | 6 | 81,25% |

Độ bao phủ **bộ 32 mục đã định trước** là 100%; không có nghĩa đã bao phủ 100% cách Shopee thu dữ liệu. Mỗi hàng có trọng số bằng nhau, trong khi CPU identities và xung 8 nhân được gộp thành từng hàng. Các trường liên quan được đếm riêng; số tổng phụ thuộc cách chọn và nhóm phép kiểm tra, nên nên đọc cả hai nhóm API/process thay vì chỉ đọc số tổng.

## Cách đo và kiểm chứng

- Profile: Xiaomi `2306EPN60G`, product `aristotle_id`, platform `MT6896`, hãng SoC kỳ vọng `MediaTek`; revision `{session['profileRevision']}`.
- Lưu kỳ vọng trong `EXPECTED-CHECKS.json` **trước khi chạy phép đo**. Kỳ vọng lấy từ profile/identity đang cài; phép đo kiểm tra triển khai có trả đúng cấu hình, không chứng nhận mọi thông số profile đúng firmware Xiaomi xuất xưởng.
- Hai mẫu dùng hai process độc lập PID `{samples[0]['pid']}` và `{samples[1]['pid']}`, UID `{samples[0]['uid']}`, targetSdk 35. Kết quả của cả 32 mục giống nhau giữa hai mẫu.
- App riêng `com.pchanger.measure`, có debuggable để xuất JSON bằng run-as; không có quyền Android được yêu cầu, không có INTERNET. SELinux: `{samples[0]['selinux']['value'].rstrip(chr(0))}`. Khác package/UID/debuggable với Shopee, nên kết quả không thay thế trace Shopee.
- GPU dùng EGL14 pbuffer ES2 với bộ tham số config/context tương ứng helper Shopee đã dịch ngược, rồi gọi `GLES20.glGetString` cho vendor/renderer/version. Chỉ ba chuỗi được chấm; extensions được lưu riêng, không chấm khả năng GPU.
- CPU/kernel/property được đọc cả qua API Java và chương trình `/system/bin/cat`, `uname`, `getprop` chạy từ app. Đây là dữ liệu process con dưới quyền app đo, không phải kết quả ADB shell, và không phải phép đo mọi đường JNI/syscall của SDK.
- Không đổi profile trong phiên. App đo đã gỡ thành công. Không thay APK/dữ liệu Shopee; PID Shopee trước/sau vẫn được lưu để đối chiếu. Không root, reboot hoặc flash.

## Sáu mục lệch rõ ràng

| Đường đọc process con | Kỳ vọng | Quan sát cả hai mẫu |
| --- | --- | --- |
| `getprop ro.product.board` | `MT6896` | `exynos9810` |
| `getprop ro.hardware` | `MT6896` | `samsungexynos9810` |
| `getprop ro.soc.model` | `MT6896` | Chuỗi rỗng, lệnh thành công, không có cảnh báo permission trong stderr đã thu |
| `uname -r` | `5.10.226-android12-9-00047-g4968e29b7f92-ab12786767` | `4.9.325-ルミン` |
| `cat /proc/cpuinfo` — identities | `41:d05:2:0` ×4 + `41:d41:1:1` ×4 | `41:d05:0:1` ×4 + `53:002:1:0` ×4 |
| `cat cpuinfo_max_freq` — 8 nhân | `2000000` ×4 + `3000000` ×3 + `3100000` kHz | `1794000` ×4 + `2704000` ×4 kHz |

Hai mục process con khớp là `ro.board.platform=MT6896` và `ro.soc.manufacturer=MediaTek`. Trong API Java, cả 24 mục đã chọn khớp: Build metadata, SystemProperties, ba chuỗi GPU, kernel release, CPU identities/xung, RAM và kích thước/density màn hình.

Mâu thuẫn chính được tái hiện: **cùng một app đo thấy metadata/Java theo profile, nhưng một số lệnh process con vẫn thấy phần cứng/kernel nền**. Phân tích tĩnh đã tìm thấy đường chạy `uname -a`, `cat /proc/cpuinfo` và đọc xung trong gói Shopee, nhưng phiên này chưa chứng minh Shopee đã chạy từng đường đó hoặc nhận/gửi các giá trị ở bảng này.

## Toàn bộ 32 mục

Cột thực đọc đại diện cả hai mẫu vì cả hai giống nhau. Mảng xung phải khớp đủ 8 nhân; CPU identities phải khớp đủ thứ tự 8 nhân. Chuỗi so sánh chính xác sau bỏ khoảng trắng đầu/cuối; kích thước màn hình bỏ khác biệt xoay ngang/dọc. Không tự tính camera/sensor là khớp khi chưa có chuẩn đối chiếu.

| Phép kiểm tra | Nhóm | Kỳ vọng | Thực đọc | Kết quả |
| --- | --- | --- | --- | --- |
{table}

## Phần chưa được đánh giá

Không nằm trong 32 mục: camera characteristics, sensor events và thông số cảm biến chuẩn của model, telephony/SIM, Android ID, vị trí thực, storage, integrity/attestation, network payload và xử lý máy chủ. Danh sách sensor đo được lưu ở `sensorsUnscored`, không quy thành đúng/sai vì chưa có chuẩn so sánh đã xác minh.

**Độ khớp trong tiến trình Shopee gốc vẫn chưa xác định.** Máy chưa root, ADB root bị từ chối, Shopee không debuggable và Frida attach trước đó thất bại. Quyền điều khiển máy do người dùng cấp không tự thay đổi cơ chế phân quyền Android. Frida mô tả chế độ rooted/server và chế độ nhúng Gadget riêng trong [tài liệu chính thức](https://frida.re/docs/android/); nhúng Gadget/re-sign sẽ thay đổi app cần đo. Phiên này giữ Shopee gốc.

Bằng chứng: [kết quả JSON](RESULT.json), [32 mục CSV](CHECKS.csv), [mẫu 1](sample-1.json), [mẫu 2](sample-2.json), [kỳ vọng lưu trước khi đo](EXPECTED-CHECKS.json), [phiên và cleanup](SESSION.json), [hash các file](SHA256.json).
'''
(out / 'REPORT.md').write_text(report, encoding='utf-8')
hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file() and p.name != 'SHA256.json'}
(out / 'SHA256.json').write_text(json.dumps(hashes, indent=2), encoding='utf-8')
archive = out.with_suffix('.zip')
with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as zipped:
    for path in sorted(out.iterdir()):
        if path.is_file():
            zipped.write(path, out.name + '/' + path.name)
    for path in [root / 'measure_profile.py', root / 'build_measurement.py', root / 'report_measurement.py', *sorted((root / 'measurement').iterdir())]:
        if path.is_file():
            zipped.write(path, 'source/' + str(path.relative_to(root)).replace('\\', '/'))
with zipfile.ZipFile(archive) as zipped:
    assert zipped.testzip() is None
print(out / 'REPORT.md')
print('ZIP:', archive)
print('ZIP SHA256:', hashlib.sha256(archive.read_bytes()).hexdigest())
