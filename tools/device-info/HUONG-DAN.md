# Bộ thu thập thông tin máy — Extended 12/10/2026

Chạy `Thu-Thap-Thong-Tin-May.bat` trong thư mục `D:\Pchanger-4.4-Extended`. Bản độc lập là `Bo-Thu-Thap-Thong-Tin-May.zip`: giải nén toàn bộ rồi chạy BAT. Máy tính cần PowerShell có sẵn trên Windows; không cần Python, Java hay mạng để thu thập.

Kết nối điện thoại, cho phép USB debugging. Chỉ kết nối một máy hoặc chọn đúng máy khi BAT hỏi. Giữ nguyên hồ sơ trong suốt lúc thu thập; không chạy ChangeInfo hoặc flash đồng thời. Báo cáo lưu ở `BaoCao-May/<thời gian>-<serial>-<mã lần chạy>/` và ZIP cạnh đó. Mở `BAO-CAO.html` hoặc `BAO-CAO.md`; gửi ZIP khi cần kiểm tra.

## Đã cập nhật cho ROM mới

- Bản sửa sau báo cáo 21:50 kiểm thêm `memory.nominalAppTotalBytes` khi hồ sơ bật RAM. Đây là dung lượng danh nghĩa mô phỏng ở API app, không phải phép đo RAM vật lý. `memoryKernelFixIncluded` trong `expected-build.json` xác nhận bộ thu thập đang tham chiếu bản dựng có sửa RAM và setter kernel Java; vẫn cần đo API sau khi cài ROM.

- APK probe schema **5**, báo cáo `COMPARISON.json` schema **3**. Bộ chạy có đủ APK, `probe-manifest.json` và checksum APK; không cài nếu hash sai.
- Đối chiếu **7 thành phần** theo `expected-build.json`: framework, services, Wi-Fi và bốn thư viện runtime 32/64-bit. Snapshot lấy từ manifest bản dựng đã sửa vòng lặp UID. `match` chỉ xác nhận file trùng bản dựng, không chứng minh boot hay mọi hook hoạt động.
- Thu trạng thái boot trước/sau, PID `system_server`, 500 dòng crash gần nhất mỗi lần và 500 dòng log main/system. Phân biệt boot chưa xong, recovery, PID thay đổi và dấu vết `StackOverflowError`/`PchangerKernel.invoke`. Log có thể là lịch sử; luôn đối chiếu thời gian và trạng thái hiện tại.
- Nếu Android chưa boot xong hoặc đang TWRP: tự bỏ qua app và các lệnh dịch vụ, vẫn lưu file/log đọc được. Không tự reboot, cài ROM hoặc chờ vào Home vô hạn. File hệ thống chưa mount/không đọc được được ghi là chưa xác minh.
- So sánh hai bản hồ sơ `/system/Utils/PchangerExtra.properties` và `/system/etc/PchangerExtra.properties`, schema/revision và thay đổi trước/sau. Ghi dấu CR trong dữ liệu đọc được để điều tra lỗi cuối dòng Windows. Hồ sơ trong app dùng Java Properties và đúng cơ chế fallback của ROM: primary đọc được nhưng schema sai thì không dùng bản dự phòng.
- Đo trực tiếp trong app: `Process.myUid`, `Os.getuid`, `Os.uname`, `os.version`, kernel release và uptime đọc qua Java. So với hồ sơ app thực sự đọc được, không dùng file kế hoạch sinh trên PC làm bằng chứng đã áp dụng.
- Đối chiếu model/product, chuỗi GPU, kích thước hiển thị logic/DPI, kernel và getter GPS thử nghiệm với các mục đang bật trong hồ sơ. Chấp nhận màn hình xoay ngang/dọc và sai số số thực GPS. Trường thiếu hoặc lỗi là `unverified`.
- Ngày cài/cập nhật được kiểm tra theo giá trị chung hoặc khoảng ngày của chế độ từng package; kiểm tra khoảng ngày chưa xác nhận đúng seed ngẫu nhiên của từng package. Sự kiện bước chân chế độ shared được đối chiếu với thời gian lấy event, base và tốc độ; không có event thì chưa xác minh.

## Phạm vi và giới hạn

Khi Android sẵn sàng, collector cài app tạm `com.pchanger.audit`, đọc hai mẫu, mỗi mẫu quan sát cảm biến khoảng 12 giây, rồi gỡ app trong bước dọn dẹp. Nếu app cùng tên đã có sẵn, giữ nguyên và bỏ qua probe. Nếu mất kết nối lúc dọn, báo cáo ghi `cleanupStatus=failed`; kết nối lại rồi chạy `adb -s SERIAL uninstall com.pchanger.audit`.

Thu Build/version/properties, CPU/kernel, RAM qua `ActivityManager.MemoryInfo`, dung lượng qua `StatFs`, GPU/OpenGL/extensions/capabilities, màn hình, pin, cảm biến và sự kiện bước chân/ánh sáng/tiệm cận, SIM, Android ID, Wi-Fi/Bluetooth, Widevine, camera, thời gian cài/cập nhật package, GPS getter/Parcel, hồ sơ và các dump hệ thống đọc được. Thiếu quyền hoặc cảm biến không có event không được coi là giá trị 0 hay đã kiểm tra thành công.

Kernel/uptime Java/libcore có thể khác ADB shell, native syscall và `SystemClock` vốn giữ giá trị thật. `kernel.releaseOnly=true` chỉ thay release, không bắt kernel build version phải giả. `Display.getRealSize` là kích thước logic có thể override, không phải kích thước panel vật lý. GPU name không thay driver/extensions/capabilities thật. Khi `memory.enabled=true`, RAM trong `ActivityManager.MemoryInfo` là dung lượng danh nghĩa của hồ sơ và available RAM được scale; không dùng kết quả đó để khẳng định RAM vật lý. Dung lượng lưu trữ, camera, CPU thô và `/proc/meminfo` vẫn cần đối chiếu riêng; tên model không tự đổi phần cứng.

GPS trong probe là `Location` tạo với đầu vào kiểm soát để thử getter/Parcel, không phải GPS fix hay vị trí thực. Raw Parcel chỉ giải mã tọa độ trên API 32 đã xác minh; API khác vẫn lưu byte Base64, getter và bản sao Parcel. Android ID khác giữa shell và app có thể bình thường theo khóa ký. Việc timestamp các package trùng nhau có thể do restore hoặc override; không tự kết luận là lỗi. Các finding `review` là điểm cần đối chiếu.

`coverage` giữ 7 mục đo trước đây; Wi-Fi scan/cell/location consistency và hành vi ứng dụng bên thứ ba vẫn chưa xác minh. `extendedVerification` chỉ đối chiếu các getter có bằng chứng; sự hiện diện của hồ sơ không chứng minh toàn bộ hồ sơ đã được áp dụng. Không có app sample thì không kết luận hook đã hoạt động.

## Chạy bằng tham số

```bat
Thu-Thap-Thong-Tin-May.bat -Serial SERIAL
Thu-Thap-Thong-Tin-May.bat -ShellOnly
Thu-Thap-Thong-Tin-May.bat -AdbPort 5038 -NoPause -NoZip
```

Mặc định ADB cổng 5037. Nếu không thấy thiết bị và cổng 5038 đã có server xViewer, collector thử server đang có; không tự mở server 5038. `-ShellOnly` bỏ qua app ngay cả khi máy đã boot; `-NoPause` không chờ Enter; `-NoZip` chỉ lưu thư mục báo cáo.

`COMPARISON.json` chứa dữ liệu chuẩn hóa; `app-1.json`/`app-2.json` và `raw/` giữ bằng chứng; `command-index.json` ghi lệnh, exit code, timeout; `metadata.json` ghi trạng thái thu/dọn; `file-hashes.json` ghi SHA-256 các file. Giữ `expected-build.json` trong báo cáo để biết bản đối chiếu.

Bộ thu không nâng root, không đổi cài đặt hệ thống/hồ sơ, không bật Wi-Fi/GPS, không format hoặc flash. App tạm và quyền của chính app là các thay đổi phục vụ đo API. Báo cáo có thể chứa IMEI/IMSI, số điện thoại, SSID, vị trí hồ sơ và định danh máy; dữ liệu chỉ lưu cục bộ, APK không có quyền Internet.

## Dựng lại từ mã nguồn

Trong workspace phát triển, dùng `python -X utf8 tools/device-info/build_probe.py --runtime D:\Pchanger-4.4-Extended`. Script yêu cầu bộ công cụ Android/JDK có sẵn, xác minh chữ ký APK, package, quyền, checksum ZIP rồi mới đồng bộ đủ 7 file collector vào bộ chạy. Chạy các kiểm tra `CollectorReleaseTest.ps1`, `CollectorReportTest.ps1` và `FingerprintChecksTest.ps1` trước khi phát hành. Sau khi thay file trong bộ chạy, cập nhật lại checksum và ZIP phát hành Extended.
# Đo CPU Java theo model — bản probe schema 6

Probe bổ sung `cpu.possible`, `cpu.present`, `cpu.online`, `cpu.maxFrequenciesKHz` và `cpu.runtimeAvailableProcessors`. Bộ đối chiếu dùng các khóa `cpu.*` trong hồ sơ app đọc được để kiểm tra dải nhân, danh tính `/proc/cpuinfo` và xung tối đa từng nhân. Thiếu dữ liệu hoặc lỗi quyền được ghi chưa xác minh. `Runtime.availableProcessors` và CPU online vẫn là phép đo thật, có thể khác hồ sơ mô phỏng; native syscall không được kiểm chứng bằng phép đo file Java này. Xung tham chiếu công khai có thể đã làm tròn. Không quy điểm đối chiếu CPU thành tỷ lệ TikTok/Shopee chấp nhận hồ sơ.

