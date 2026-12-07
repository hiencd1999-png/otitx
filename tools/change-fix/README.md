# Sửa Change sau bản vá View — 22/10/2026

Lỗi Backup Full Data tại B7 trong log ngày 23/10/2026 đã có bản sửa riêng: [tools/backup-fix/README.md](../backup-fix/README.md).

Việc dọn các thuộc tính `org.elixir.*` và `ro.elixir.*` khi Change: [tools/rom-properties-fix/README.md](../rom-properties-fix/README.md).

Mapping hãng SoC theo platform và đường dẫn wallpaper trung tính: [tools/profile-metadata-fix/README.md](../profile-metadata-fix/README.md).

Lần Change gần nhất, operation `977ad1f0-8bf6-46dc-b45f-21460df385d6`, thất bại lúc 21:32:40 ngày 21/10/2026 (UTC+7). Log báo `Install matching Extended services first` ngay sau `RECOVERY_READY`, trước `PREFLIGHT_OK`.

Nguyên nhân: resource `pchanger-extra/apply-profile.sh` trong tool chỉ chấp nhận SHA-256 services.jar cũ `50189e…64328`. Bản vá View đã cài và tích hợp trong ROM dùng `92518a…721c`, nên bị kiểm tra tương thích từ chối. `PreparedProfile` dùng chung resource này cho cả preflight và áp hồ sơ.

Bản sửa chỉ thay resource đó trong `data/app/OtisTX-changer.jar`: chấp nhận chính xác hai hash trên; file lạ, thiếu file hoặc hash sai vẫn bị từ chối, kèm hash quan sát được trong lỗi. Các lớp Java, tính năng View, danh bạ, kiểm tra framework/native/Wi-Fi và giao dịch ghi hồ sơ giữ nguyên từng byte.

Đã áp dụng vào JAR chính, lưu bản trước sửa trong `data/app/backups/change-compat-*.jar`, cập nhật `SHA256SUMS.json`. Chi tiết ở `dist/BUILD.json`. Mở `Mo-OtisTX-changer.cmd` để nạp bản sửa.

Kiểm chứng: chạy shell guard với hai bản hợp lệ, hash lạ, hash sai định dạng và file thiếu; kiểm tra cú pháp shell, tính lặp lại, CRC/phạm vi thay đổi JAR; gọi `PreparedProfile.preflightScript` và `PreparedProfile.script` thật dưới JVM verifier. Đối chiếu hash với payload trong ROM cài đặt.

Chưa chạy lại Change trên điện thoại vì `adb devices -l` không có thiết bị. Không reboot, flash hoặc format thiết bị trong lần sửa này.

Để tạo và áp dụng lại sau khi build tool mới, đóng tool rồi chạy `python tools/change-fix/build.py`. Script giữ lại mọi resource/class hiện có và từ chối sửa nếu cấu trúc guard không đúng dự kiến.

## Quy trình build hiện tại

Các ghi chú triển khai ở trên mô tả bản phát hành lịch sử. Quy trình mới tách build khỏi triển khai; xem [hướng dẫn build và phát hành](../../docs/BUILD-AND-RELEASE.md). Dependency được nhập vào `dependencies/` theo lock; không lấy SDK hoặc thư viện từ cache `work/`.
