# OtisTX changer — Cài Galaxy S9 Exynos starlte

Chỉ chạy **CaiDatSach.bat** trong thư mục này. Bộ cài tự xác nhận `CAI-OTISTX` và `FORMAT-DATA` khi bắt đầu một lần cài sạch, cài ROM/recovery OtisTX rồi khởi động Android và xác nhận Home.

**Bộ cài ROM không yêu cầu cài APK trước.** Kiểm tra file dùng riêng `ROM-SHA256SUMS.json` trong thư mục này; `SHA256SUMS.json` ở thư mục tool là danh sách cho toàn bộ gói. Các sửa lỗi đã tích hợp, không cần chép bản vá hoặc thay manifest thủ công. Giải nén gói đầy đủ vào thư mục mới để tránh lẫn file cũ.

**Cập nhật View 21/10/2026:** ROM đã tích hợp bản sửa cho phép cửa sổ `com.shopee.vn` xuất nội dung dù Shopee đặt FLAG_SECURE; nội dung Shopee có thể xuất hiện trên View và ảnh chụp màn hình. Xử lý các ứng dụng khác và chính sách cấm chụp do quản trị thiết bị được giữ. Bản vá services.jar đã cài riêng trên máy hiện tại, Android đã boot và kiểm tra policy đạt; chưa cài sạch lại toàn bộ gói ROM sau thay đổi này.

**Cài sạch xóa ứng dụng và toàn bộ bộ nhớ trong. Hãy sao lưu dữ liệu ra PC trước khi chạy.** Cần đúng một Galaxy S9 Exynos `starlte`, đã mở khóa bootloader, có TWRP hoạt động và USB/ADB. Đóng xViewer trước khi cài. S9+ và S9 Snapdragon bị từ chối.

Nếu lần trước đã Format Data rồi lỗi trước khi ghi ROM, cùng file này tự chọn tiếp tục và **không Format Data lần nữa** khi checkpoint, đúng máy và trạng thái dữ liệu được xác minh. Riêng lỗi `unzip: short read` của gói ZIP64 cũ phải có log chứng minh giải nén dừng trước bước ghi ROM và máy vẫn ở đúng phiên TWRP đó. Giữ nguyên `BoCai/Logs/`; không xóa checkpoint để ép chạy lại. Nếu thiếu bằng chứng hoặc kết quả ghi ROM chưa rõ, bộ cài dừng để kiểm tra, không tự xóa dữ liệu hay flash lại.

Gói đã đổi sang ZIP32 tương thích với BusyBox unzip trong TWRP của S9. Bộ cài kiểm tra cấu trúc ZIP trước Format Data, checksum trên PC/điện thoại, model, recovery đang bận, dung lượng, kích thước recovery, đọc lại recovery và xác nhận Home. Updater ghi các mốc tiến độ để phân biệt lỗi trước và sau khi bắt đầu ghi phân vùng.

Thiết kế **OtisTX Orbit Blue** dùng logo O/quỹ đạo/điện thoại theo mẫu tham khảo, xanh navy–cyan. Boot animation có 48 khung hình, logo recovery và màn hình mở đầu recovery được thay đồng bộ. Hình nền mặc định 1440 × 2960 nằm tại `/product/etc/wallpaper.png`; ROM cấu hình qua `ro.config.wallpaper` trong `/product/etc/build.prop`. Hình nền dùng khi cài sạch hoặc chưa có hình nền người dùng; khôi phục Full Data có thể khôi phục cả hình nền cũ.

Xem `Branding/OtisTX-visual-preview.png`, `OtisTX-logo.png`, `OtisTX-icon.png`, `OtisTX-wallpaper.png` và nguồn mô tả thiết kế trong `Branding/ASSET-PROMPTS.md`. Màn hình Samsung do bootloader hiển thị trước Android vẫn thuộc firmware của máy. ROM ở `BoCai/RomInstall/OtisTX.zip`; backend ở `BoCai/Install-OtisTX.ps1`. Giữ nguyên cấu trúc thư mục.

Log và checkpoint nằm trong `BoCai/Logs/`. Recovery cũ được sao lưu vào `/sdcard/OtisTX-backups/` khi cài; chép bản sao lưu ra PC trước lần Format Data tiếp theo.

Đây là bản đóng gói binary Elixir 2.0 / Android 12.1 EXP1 R4 Extended. Các định danh runtime `ro.pchanger.*`, tệp hồ sơ và JNI được giữ để tương thích tool. Gói ghi SYSTEM, VENDOR, BOOT và RECOVERY. Bản hình ảnh mới đã kiểm tra CRC, 72 mục ZIP32, 54 checksum payload, PNG/XML recovery, bootanimation, SHA-1 header recovery và cơ chế hình nền trong framework thực tế. Script cấu hình hình nền đã kiểm tra trên fixture PC với quyền/SELinux mô phỏng. Kernel, DTB, BOOT và dữ liệu VENDOR gốc được giữ nguyên trong gói. Lần cài trên máy ngày 20/10 đã xác minh đúng tệp boot animation và hình nền mới, nhưng phát hiện bản trước ghi cấu hình vào nhầm `/product/build.prop`. Bản hiện tại sửa sang `/product/etc/build.prop`, giữ các cấu hình gốc và thêm kiểm tra `getprop` cùng checksum hình ảnh sau khi Android khởi động; bộ cài chỉ ghi checkpoint Complete khi các kiểm tra này đạt. Hình nền đã được áp lại thành công trên máy hiện tại mà không Format Data. Chưa cài lại toàn bộ bản sửa đường dẫn để kiểm tra lần khởi động sạch.
