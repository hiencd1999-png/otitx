# OtisTX changer 1.1 — sửa hiển thị trên Windows

Giao diện trước sửa bật cache bitmap cho toàn bộ root (`setCache(true)`, `CacheHint.SPEED`) và dùng cửa sổ `TRANSPARENT`. Các bề mặt trong suốt, popup/tooltip và cache toàn cửa sổ là các điểm có thể gây vệt đen khi driver đồ họa vẽ lại. Tooltip cũ còn xuất hiện sau chỉ 100 ms; CSS của tab được chọn có nền chữ tối riêng.

Bản 1.1 tắt cache bitmap của root, dùng cửa sổ `UNDECORATED` với nền đặc và mặc định khởi tạo Prism software trước JavaFX để tránh đường vẽ D3D của giao diện Windows. Phím đóng, thu nhỏ, kéo và đổi kích thước vẫn dùng xử lý hiện có. View trên điện thoại chạy bằng tiến trình riêng.

Tooltip nút dùng nền đặc, bỏ bóng, hiện sau 450 ms; icon trong nút không nhận chuột riêng. Tab đang chọn và tiêu đề khung dùng nền đồng bộ. Không cài vòng lặp quét giao diện theo chuyển động chuột.

Nhãn phiên bản và `Implementation-Version` của JAR là **1.1**. Hằng tương thích nội bộ của bộ công cụ/ROM gốc được giữ nguyên để không thay đổi logic xử lý dữ liệu. Danh bạ, Change, Restore, Wi-Fi và mở một link Shopee được giữ nguyên chức năng.

Đã kiểm thử bằng FXML thật, JVM verifier, thao tác hover/arm/disarm liên tục và kiểm thử hồi quy nút Shopee. `dist/RENDERING-TEST.log` xác nhận pipeline `SWPipeline`, khoảng nhịp trung vị 16 ms, phân vị 95 khoảng 17 ms trong bài kiểm thử giao diện 3 giây. Đây là nhịp vẽ của bài kiểm thử, không phải đo độ trễ mọi thao tác ADB. `dist/UI-1.1.png` là ảnh dựng từ giao diện kiểm thử, không phải ảnh chụp cửa sổ người dùng.

Đã triển khai vào `data/app/OtisTX-changer.jar`, cập nhật checksum và mở lại tool. Bản trước sửa ở `data/app/backups/ui-1.1-<hash>.jar`. Xem `dist/BUILD.json` và `dist/RUNTIME.json`. Build từ JAR trước vá bằng `python tools/ui-1.1/build.py`; bộ build từ chối vá lặp nếu ABI đầu vào không còn đúng.
