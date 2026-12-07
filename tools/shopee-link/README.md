# Mở một link Shopee trên từng máy

Tab **Change** có đúng một ô **Link Shopee**, đặt bên dưới phần thông tin thiết bị trước Change. Nhập một URL rồi bấm biểu tượng túi Shopee màu cam ở trên nút Wi-Fi của thẻ máy muốn mở. Mỗi lần bấm chỉ gửi đúng URL đang nhập tới máy đó bằng `am start -a android.intent.action.VIEW -p com.shopee.vn -d '<URL>'`. Không tự chạy khi Change, không chọn hoặc chuyển sang link khác.

Link được tự lưu tại `data/extended/shopee-link.txt` và nạp lại khi mở tool. Chấp nhận link Shopee Việt Nam và link rút gọn Shopee; giữ nguyên tham số truy vấn. Dữ liệu URL được quote khi gửi qua shell. Máy được tra theo key hiện tại, không tự chuyển sang một máy khác khi máy chọn mất kết nối.

Nguồn và bộ build ở thư mục này. Build dùng JAR hiện tại, chỉ sửa FXML của màn hình chính, thêm hai lớp xử lý link và nối hook vào `DeviceWifiUi`. Các bản sửa Change, View và helper danh bạ được giữ nguyên byte. JAR trước cập nhật nằm trong `data/app/backups/shopee-link-<hash>.jar`.

`dist/BUILD.json` ghi build và trạng thái triển khai. `ShopeeLinkTest` kiểm tra một ô nhập, một nút trên từng máy, URL và query nguyên vẹn, lưu/đọc lại, chọn ADB theo key sau đổi serial, lỗi thiếu app và vị trí trên Wi-Fi. `dist/UI-PREVIEW.png` là ảnh dựng kiểm thử JavaFX, không phải ảnh chụp cửa sổ đang chạy.

Build: `python tools/shopee-link/build.py`. Sau đó đóng tool và chạy `powershell -NoProfile -ExecutionPolicy Bypass -File tools/shopee-link/Deploy.ps1`; có thể dùng `-Restart` để cập nhật và mở lại khi mọi tác vụ đã kết thúc. Bộ build từ chối thêm hook lần hai.
