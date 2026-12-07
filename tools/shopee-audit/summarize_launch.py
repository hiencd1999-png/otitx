"""Summarize passive observations without treating absent traces as failures."""
import collections
import hashlib
import json
import pathlib
import re
import subprocess
import sys

out = pathlib.Path(sys.argv[1]).resolve()
session = json.loads((out / 'SESSION.json').read_text(encoding='utf-8'))
logs = (out / 'app-logcat.txt').read_text(encoding='utf-8')
followup = out / 'online-followup-logcat.txt'
online_logs = followup.read_text(encoding='utf-8') if followup.exists() else ''
samples = json.loads((out / 'process-samples.json').read_text(encoding='utf-8'))
hooks = collections.Counter(re.findall(r'SPDBG\s+: .*?uid=' + str(session['uid']) + r' .*?key=([^\s]+)', logs))
fatal = [line for line in logs.splitlines() if re.search(r'FATAL EXCEPTION|Fatal signal|ANR in ', line)]
network = subprocess.run(['adb', '-s', session['serial'], 'shell',
                          'cmd wifi status; dumpsys connectivity'], capture_output=True, timeout=15)
net_text = network.stdout.decode('utf-8', errors='replace')
(out / 'network-after.txt').write_text(net_text, encoding='utf-8')
result = dict(launchSucceeded='Status: ok' in (out / 'launch.txt').read_text(encoding='utf-8'),
              samples=len(samples), mainPid=(out / 'pid-after.txt').read_text().strip(),
              propertyHookCalls=dict(hooks), propertyHookUniqueKeys=len(hooks),
              propertyReturnValuesLogged=False, comparableFieldPairs=0, matchPercentage=None,
              fatalSignatures=fatal, profileUnchanged=session['profileUnchanged'],
              wifiDisconnected='Wifi is not connected' in net_text,
              noDefaultNetwork='Active default network: none' in net_text,
              note='No comparable in-process identity values captured; null percentage means unknown, not zero effectiveness.')
result['onlineFollowupHookLines'] = len(re.findall(r'SPDBG\s+: .*?uid=' + str(session['uid']) + r' ', online_logs))
result['onlineFollowupFatalSignatures'] = [line for line in online_logs.splitlines() if re.search(r'FATAL EXCEPTION|Fatal signal|ANR in ', line)]
(out / 'RESULT.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
hook_rows = '\n'.join('| `' + key + '` | ' + str(count) + ' |' for key, count in sorted(hooks.items()))
report = f'''# Quan sát Shopee 3.61.28 khi khởi động

Phiên trên máy thật ngày 23/10/2026, UID `{session['uid']}`, PID chính `{result['mainPid']}`. Mở app từ trạng thái chưa chạy, theo dõi 23 mẫu process trong khoảng 44 giây sau lệnh mở app. Thời gian trên máy tính và log điện thoại khác nhau; không dùng hai đồng hồ này để tính độ trễ.

**Đã mở app và thấy hook của tool hoạt động dưới UID Shopee. Chưa thu được cặp giá trị kỳ vọng/thực đọc trong Shopee để tính phần trăm khớp.** Không thay bằng số 0% hoặc 92,1% của probe cũ.

## Quan sát trực tiếp

- `am start -W`: `Status: ok`, cold start, `TotalTime: 4991 ms`. PID chính giữ nguyên trong các mẫu đầu/giữa/cuối; không thấy chữ ký Java fatal/native fatal/ANR trong log UID đã thu. Đây là kiểm tra có giới hạn, không bảo đảm mọi process con ổn định.
- Có cảnh báo phản chiếu từ `PchangerKernel` trong process chính và CoreService. Điều này chứng minh code hook được gọi, chưa xác nhận giá trị trả về đúng profile.
- Có `{sum(hooks.values())}` dòng `SPDBG` với `{len(hooks)}` key khác nhau, cùng UID Shopee. Log ghi nhánh `USB/mapped spoof`, không ghi giá trị trả về. Không có call stack để quy toàn bộ lời gọi cho một collector cụ thể.
- Process con `app_process` thực thi entry point `com.shopee.shpssdk.uuuvuvvww.uuwuuvvvu` xuất hiện trong mẫu process và log AndroidRuntime. CameraManager kết nối camera service; chưa có dữ liệu camera characteristics trong log.
- Có thông báo linker namespace liên quan lời gọi từ `libshpssdk.so`; chưa đủ để kết luận SDK hỏng hoàn toàn hoặc gây crash.
- App báo lỗi DNS `log-collector.shopee.vn`. Ảnh cuối phiên hiện **Không có kết nối**. Đến lúc tổng hợp, trạng thái mạng đã thay đổi: {'chưa có default network' if result['noDefaultNetwork'] else 'đã có default network'}. Không dùng log lỗi lúc offline để kết luận phiên online thất bại. Chưa thu payload để đánh giá luồng gửi dữ liệu.
- Thu bổ sung khoảng 20 giây log khi máy đã có mạng, giữ nguyên app đang chạy, không thao tác giao diện: có thêm `{result['onlineFollowupHookLines']}` dòng hook. Không có thêm cặp giá trị identity để so sánh. Thao tác của người dùng trong thời gian này không phải hành động của collector; không suy kết quả đăng nhập từ log này.

| Property có log hook | Số dòng |
| --- | ---: |
{hook_rows}

## Phạm vi còn thiếu

Không có giá trị thực đọc cho Build/model/SoC, CPU qua process con, GPU, RAM, camera, sensor và native collectors để đối chiếu profile. Các file `shell-*-not-app-values.txt` là số liệu ADB shell; `profile-before.txt` là cấu hình, không phải kết quả Shopee đã đọc.

ADB có quyền shell, `run-as` báo package không debuggable, `/proc/PID/maps` bị từ chối và Frida attach thất bại vì chưa có frida-server truy cập được. Không cài server/gadget, không sửa APK/ROM, không thay return values, không xóa dữ liệu/log hệ thống, không đăng nhập hoặc thu payload mạng. Hồ sơ trước/sau giống nhau.

Để tính độ khớp cần một cơ chế quan sát trong process được hỗ trợ. Chỉ kết nối mạng chưa đủ để tính phần trăm API/native khớp. Không suy từ việc mở app thành kết luận máy chủ chấp nhận identity.

Bằng chứng: [launch](launch.txt), [log UID](app-logcat.txt), [process samples](process-samples.json), [ảnh cuối phiên](screen-after.png), [lỗi attach](frida-attach-check.txt), [kết quả máy đọc](RESULT.json). Hash được lưu trong `SHA256.json`.
'''
(out / 'REPORT.md').write_text(report, encoding='utf-8')
hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir()
          if p.is_file() and p.name != 'SHA256.json'}
(out / 'SHA256.json').write_text(json.dumps(hashes, indent=2), encoding='utf-8')
print(json.dumps(result, ensure_ascii=False, indent=2))
