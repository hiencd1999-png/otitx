# Mapping hãng SoC và đường dẫn wallpaper — 23/10/2026

Đã áp dụng vào JAR chính và tích hợp đường dẫn wallpaper mới vào ROM/bộ cài. Trên máy đã cài bản cũ, hai thay đổi có hiệu lực ở lần Change và reboot tiếp theo bằng tool mới. Lần dựng này không chạy Change, reboot, format hay flash điện thoại.

Đã tách thành [ZIP tool](../../release/OtisTX-changer-1.1-Tool.zip) và [ZIP bộ cài ROM](../../release/OtisTX-S9-EXP1-ROM-Setup.zip). Hash toàn ZIP, JAR bên trong, JAR đang dùng và ROM đều được đối chiếu khớp; xem `release/RELEASE.json`.

Kiểm tra chỉ đọc sau lượt Change do người dùng chạy (`0dfd7be9-09a2-4dcf-b51e-c180713c1479`, log `END SUCCESS`) xác nhận trên profile hiện tại: `MT6896 → MediaTek`, wallpaper ở `/product/etc/wallpaper.png`, hash ảnh đúng và đường dẫn cũ không còn. Bằng chứng trong `dist/DEVICE-VERIFICATION.json`. Qualcomm đã qua kiểm tra script với dữ liệu giả lập; lần kiểm tra thiết bị này dùng profile MediaTek.

## Mapping SoC

Commit đọc platform của identity đang áp dụng, không lấy hãng chip từ `ro.product.manufacturer`. Các platform `sm…`, `msm…`, `sdm…`, `apq…` trả Qualcomm; `mt…` trả MediaTek; `exynos…`, `samsungexynos…` trả Samsung. Platform chưa biết giữ giá trị hiện có. Với profile ASUS `sm8475`, `ro.soc.manufacturer` được chuẩn hóa thành `Qualcomm`.

Chuẩn hóa các định nghĩa hiện có trong bảy file build.prop đã có snapshot, gộp định nghĩa trùng; nếu thiếu thì chỉ thêm vào build.prop system. Không sửa `ro.hardware`, `ro.boot.hardware`, `ro.product.board`, các khóa EGL/Vulkan/keystore hoặc RIL.

## Wallpaper

Đường dẫn mới: `/product/etc/wallpaper.png`. Nội dung ảnh giữ nguyên, SHA-256 `bf19a09a6a8ad232407c8d3291a2a9ffadd08270be2ee03e1007aa5092c11557`.

Change đưa cả đường dẫn cũ và mới vào snapshot. Nếu có asset cũ, xác minh đúng hash ảnh đi kèm, sao chép/kiểm tra quyền và nhãn SELinux tại đường dẫn mới, kiểm tra nội dung trùng rồi bỏ file cũ. Asset đích khác nội dung hoặc thiếu ảnh đang được tham chiếu làm bước Change thất bại để rollback. Chỉ cập nhật property trỏ đúng đường dẫn cũ; tham chiếu wallpaper tùy chỉnh được giữ nguyên. Ghi lại property qua inode cũ và tính hash sau khi chuẩn hóa.

ROM mới đổi tên entry ảnh, sửa `manifest.tsv`, `SHA256SUMS`, script cấu hình wallpaper và kiểm tra sau cài trong `Install-OtisTX.ps1`. Backend vẫn kiểm hash ảnh và boot animation. ROM SHA-256, manifest bộ cài và manifest gốc đều được cập nhật; ROM trước sửa được lưu trong `work/ROM-before-wallpaper-*.zip`.

## Kiểm chứng

`dist/PC-TESTS.log`: script commit thật và CheckedShell, chín trường hợp platform, metadata trùng/thiếu, platform chưa biết, di chuyển ảnh, chạy lặp, thiếu/xung đột asset, wallpaper tùy chỉnh, inode và thuộc tính driver; hồi quy Elixir, Change/View, updater và Backup B7. JVM verifier đã đạt.

`dist/ROM-BUILD.json`: CRC/ZIP32, 54 checksum payload và phạm vi thay đổi ROM. `test_rom.py` chạy script visual-defaults thật, kiểm ảnh thiếu trước khi ghi property, đường dẫn mới và tính lặp lại. `Test-VisualBackend.ps1` chỉ nạp hàm kiểm tra thật, giả lập phản hồi đọc để thử đường dẫn đúng/sai, component và checksum.

Dựng PC từ JAR nền có bản sửa Elixir: `python tools/profile-metadata-fix/build_pc.py`. Dựng ROM từ ROM nền trước thay đường dẫn: `python tools/profile-metadata-fix/build_rom.py`. Các script từ chối baseline khác dự kiến; không chạy lặp trên artifact đã vá. ZIP đầy đủ được tạo bằng `python tools/package-release.py`.

## Quy trình build hiện tại

Các ghi chú triển khai ở trên mô tả bản phát hành lịch sử. Quy trình mới tách build khỏi triển khai; xem [hướng dẫn build và phát hành](../../docs/BUILD-AND-RELEASE.md). Dependency được nhập vào `dependencies/` theo lock; không lấy SDK hoặc thư viện từ cache `work/`.
