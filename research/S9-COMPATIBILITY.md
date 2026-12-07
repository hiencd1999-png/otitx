# Bản tham khảo android-override-a10 và đánh giá tương thích S9

Ngày: 25/10/2026.

## Trạng thái

- Nguồn: https://github.com/ziachi/android-override-a10
- Bản clone: `research/android-override-a10`.
- Commit: `5442c0f73fc02fec305a6fa2f426cf73756cd488`.
- Kiểu clone: shallow, không tải submodule.
- Giấy phép trong repo: Apache-2.0.
- Trạng thái phát triển ROM: **chưa port, chưa build, chưa kiểm thử boot, chưa có ROM để flash**.
- Không thay đổi mã trong bản clone, JAR tool, ROM hoặc hai ZIP phát hành hiện tại.

## Đối chiếu nền tảng

| Mục | Repo đã clone | Dự án S9 hiện tại |
| --- | --- | --- |
| Nền Android công bố | Android 10 / API 29 | Android 12L / API 32 |
| Thiết bị tác giả công bố build thành công | Xiaomi Redmi 4X / santoni | Galaxy S9 Exynos / starlte |
| Dạng nội dung | Thành phần framework patch, ứng dụng Settings, cấu hình, SELinux policy và tài liệu | Tool PC, gói cài ROM binary và các bản sửa cục bộ |
| Source tree AOSP đầy đủ trong repo clone | Không có | Chưa xác lập cây source ROM đầy đủ để build S9 từ nguồn |
| Device tree / vendor tree / kernel tree S9 trong repo clone | Không có | Không được cung cấp bởi repo clone |
| Ảnh ROM / boot / recovery build từ bản clone | Không có | Các ảnh hiện có thuộc gói ROM đang dùng, không phải sản phẩm build của bản clone này |

Ứng dụng Settings của repo khai báo API 29, shared UID hệ thống và các quyền hệ thống. Không xem đây là APK thông thường có thể cài để thay cho việc tích hợp vào một ROM tương thích.

Từ các khác biệt trên, chỉ clone repo chưa tạo ra một ROM S9. Kết quả build được tác giả công bố cho thiết bị/nền khác cũng chưa chứng minh tương thích với S9 API 32.

## Phạm vi có thể tiếp tục theo hướng kiểm thử ROM

Có thể khảo sát cấu trúc giao diện cấu hình, định dạng dữ liệu, phân quyền, trạng thái chẩn đoán và quy trình build/kiểm thử của một ROM do người dùng kiểm soát. Cần xác lập source tree và baseline S9 tương thích trước khi có thể tạo và kiểm chứng một bản ROM mới.

Không phát triển hoặc port cơ chế giả mạo nhận dạng/chứng thực nhằm né kiểm tra của Shopee theo mục đích đã nêu trong cuộc trao đổi. Bản clone được giữ làm tài liệu tham khảo; không tích hợp các cơ chế đó vào tool hay ROM hiện tại.

## Nguồn đã đối chiếu

- `android-override-a10/README.md`: nền Android, cấu trúc và phạm vi thiết bị được công bố.
- `android-override-a10/packages/OverrideSettings/AndroidManifest.xml`: API và quyền ứng dụng.
- Danh sách file theo Git: xác nhận đây không phải cây source AOSP/S9 đầy đủ và không có ảnh ROM trong các mẫu artifact đã kiểm tra.
- `../tools/device-info/expected-build.json`: nền API 32 và thiết bị starlte của dự án hiện tại.
