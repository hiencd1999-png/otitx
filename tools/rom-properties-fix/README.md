# Dọn thuộc tính Elixir khi Change — 23/10/2026

Thiết bị đang chạy bản cũ còn `org.elixir.version`, codename Avalanche, build_type OFFICIAL, maintainer TungPham và các thuộc tính Elixir khác trong `getprop`. Kiểm tra chỉ đọc cũng tìm thấy `org.elixir.ota.version_code=twelve` trong `/product/etc/build.prop`, với `/product` trỏ tới `/system/product`.

Bản sửa dọn các dòng gán thuộc tính thuộc hai namespace `org.elixir.*` và `ro.elixir.*` trong bảy đường dẫn build.prop mà ROM này sử dụng: system, system_ext, vendor/odm, vendor, vendor_dlkm và hai vị trí product. Hai file product được đưa vào snapshot trước khi ghi; các file product không tồn tại được bỏ qua. Năm file bắt buộc cũ vẫn được kiểm tra đầy đủ.

Dọn trong giao dịch Change hiện có, trước khi tính hash xác nhận commit và trước reboot. Ghi lại vào inode cũ để giữ owner, mode và nhãn SELinux; kiểm tra không còn key Elixir và tính SHA-256 sau dọn. Lỗi vẫn giữ cơ chế rollback hiện có. Các thuộc tính khác được giữ nguyên.

Preflight/writer không còn đòi `org.elixir.version=2.0`, vì thuộc tính này sẽ bị dọn. Điều kiện thay thế yêu cầu `ro.build.version.sdk=32`; các hash runtime/native/Wi-Fi/framework/services, kiểm tra TWRP, thiết bị starlte và nguồn mount vẫn nguyên vẹn.

Tool hiện đang mở nên bản sửa được chuẩn bị trong `data/app/OtisTX-changer-properties.pending.jar`. **Đóng tool rồi mở lại `Mo-OtisTX-changer.cmd`** để launcher áp dụng JAR đã kiểm tra và giữ JAR cũ trong `data/app/backups/rom-properties-*.jar`. Sau đó, việc dọn thuộc tính trên điện thoại có hiệu lực ở **lần Change và reboot tiếp theo**. Lần sửa này không thực hiện Change, reboot, format hay ghi vào điện thoại.

JAR riêng ở `dist/OtisTX-changer-properties-fix.jar`; kết quả kiểm tra và trạng thái staged/deployed nằm trong `dist/BUILD.json`, `dist/TESTS.log`. Tạo lại bằng `python tools/rom-properties-fix/build.py` từ JAR nền chưa có bản sửa này.

Đã phát hành [ZIP tool](../../release/OtisTX-changer-1.1-Tool.zip) và [ZIP bộ cài ROM riêng](../../release/OtisTX-S9-EXP1-ROM-Setup.zip) với các bản sửa đã tích hợp. CRC, hash từng file, Java, launcher và kiểm tra bộ cài sau giải nén đều đạt; xem `release/RELEASE.json` và file `.zip.sha256` cạnh ZIP.

Đã kiểm tra script commit thật và bản bọc CheckedShell trên file giả lập: xóa đủ namespace, giữ byte các dòng khác và inode, chạy lặp lại, thiếu file product, thiếu file bắt buộc và lỗi sed. Đã kiểm tra updater từ chối JAR sai hash, giữ bản cũ, cập nhật checksum và chạy lại an toàn. Kiểm tra JVM, tương thích Change/View và hồi quy lỗi Backup B7 đều đạt. Chưa chạy Change bằng bản sửa trên điện thoại.

## Quy trình build hiện tại

Các ghi chú triển khai ở trên mô tả bản phát hành lịch sử. Quy trình mới tách build khỏi triển khai; xem [hướng dẫn build và phát hành](../../docs/BUILD-AND-RELEASE.md). Dependency được nhập vào `dependencies/` theo lock; không lấy SDK hoặc thư viện từ cache `work/`.
