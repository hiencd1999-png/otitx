# Sửa Backup Full Data dừng nhầm tại B7 — 23/10/2026

Log Shopee tự động `20853b1d-f71a-4c12-8e18-fe4f97d61abc` cho thấy `twrp backup D data` đã hoàn tất, tạo digest và sao lưu 851 MB. TWRP đồng thời in `Failed to mount '/preload' (Invalid argument)` khi cập nhật thông tin phân vùng. `AutomationHooks.shell` gọi `RestoreFlow.verifiedOutput`, hàm này từ chối mọi phản hồi chứa `Failed`, nên Worker báo `ADB command failed` trước bước đóng gói và tải backup về PC. Log này chưa xác nhận có bản Full Data đầy đủ trên PC.

`BackupOutput` chỉ chấp nhận cảnh báo chính xác trên khi lệnh chỉ backup phân vùng `D`, có dòng `[BACKUP COMPLETED IN … SECONDS]` và token thành công của lần chạy nằm riêng một dòng. Các lỗi còn lại vẫn qua bộ kiểm tra nghiêm ngặt cũ. Phản hồi/log vẫn giữ cảnh báo `/preload`. Bộ kiểm tra Restore dùng chung không bị sửa. Log Worker giờ ghi cả chuỗi nguyên nhân thay vì chỉ `ADB command failed`.

Đã áp dụng vào `data/app/OtisTX-changer.jar`, cập nhật `SHA256SUMS.json` và giữ JAR cũ trong `data/app/backups/backup-validation-*.jar`. Chỉ thay `AutomationHooks.class` và thêm `BackupOutput.class`; mọi entry khác giữ nguyên nội dung. Chi tiết hash và kiểm tra ở `dist/BUILD.json`, `dist/TESTS.log`.

Kiểm chứng trên JAR thật với `-Xverify:all`: tái hiện lỗi bằng JAR cũ từ đúng phản hồi TWRP trong log; kiểm tra 19 lệnh ADB giả lập trên JAR đã sửa, gồm LF/CRLF, thiếu token, thiếu hoàn tất, lỗi `/data`, lỗi digest/tar, Restore/format không bị nới kiểm tra, tải thiếu byte, trạng thái backup chưa lưu và log nguyên nhân gốc. Kiểm tra tương thích Change/View trước đó vẫn đạt. Không có thiết bị trong `adb devices -l`, nên chưa chạy lại trên điện thoại.

Mở lại `Mo-OtisTX-changer.cmd` tại thư mục dự án này để nạp bản sửa. Nếu đang dùng bản ở ổ E như đường dẫn trong log, đóng tool rồi thay `data/app/OtisTX-changer.jar` của bản đó bằng `dist/OtisTX-changer-backup-fix.jar` (đổi tên thành `OtisTX-changer.jar`); giữ JAR cũ để có thể phục hồi.

Bản sửa B7 tích hợp sẵn trong [ZIP tool](../../release/OtisTX-changer-1.1-Tool.zip). [Bộ cài ROM](../../release/OtisTX-S9-EXP1-ROM-Setup.zip) phát hành riêng. Giải nén tool vào thư mục mới rồi mở `Mo-OtisTX-changer.cmd`. Kiểm tra CRC, hash từng file, Java, launcher và bộ cài ROM sau giải nén đều đạt; checksum toàn ZIP nằm trong file `.zip.sha256` kế bên. Chi tiết trong `release/RELEASE.json`.

Tạo, kiểm tra và áp dụng lại sau khi có JAR nền mới: `python tools/backup-fix/build.py`. Script từ chối cập nhật khi tool đang mở hoặc cấu trúc hook khác dự kiến; chạy lại trên đúng bản đã sửa sẽ không thay đổi JAR.

## Quy trình build hiện tại

Các ghi chú triển khai ở trên mô tả bản phát hành lịch sử. Quy trình mới tách build khỏi triển khai; xem [hướng dẫn build và phát hành](../../docs/BUILD-AND-RELEASE.md). Dependency được nhập vào `dependencies/` theo lock; không lấy SDK hoặc thư viện từ cache `work/`.
