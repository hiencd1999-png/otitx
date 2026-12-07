# Sửa các tác vụ làm đứng giao diện — OtisTX changer 1.1

Bản sửa giữ phiên bản **1.1**, áp dụng vào `data/app/OtisTX-changer.jar` và mở lại tool.

Các điểm đã tìm và xử lý từ mã đang đóng gói:

- **Reload Devices:** phần sắp xếp máy gọi ADB trên JavaFX Application Thread. Đưa phần này ra nền, chỉ đọc mỗi định danh một lần trong lượt Reload, chặn bấm trùng và mở lại nút sau khi lượt nạp hoàn tất.
- **Bấm thẻ máy:** lệnh shell đọc trạng thái chạy ngay trên UI. Đưa ra nền, dùng timeout 5 giây và gộp bấm trùng. Click từ nút con không còn kích hoạt thêm lệnh đọc trạng thái của thẻ.
- **Kéo thả URL:** chuyển hai đường mở URL bằng ADB sang nền. Nhánh gửi file vốn chạy nền được giữ nguyên.
- **Danh sách backup:** quét thư mục và đọc metadata ở worker, cập nhật ObservableList ở FX. Lượt quét cũ không đè kết quả khi đổi thư mục hoặc yêu cầu tải lại.
- **Đổi tên/chuyển vào thư mục remove/xóa backup:** xử lý file ở worker riêng, khóa riêng bảng trong lúc chạy; hộp xác nhận xóa vẫn nằm trên FX. Đổi tên ghi lại metadata từ bản chụp không gắn với bảng trước khi tải lại.
- **Link Shopee:** đọc và lưu file ở một hàng đợi nền. Kết quả đọc chậm không ghi đè link vừa nhập; các lần lưu được giữ đúng thứ tự. Lệnh mở URL vẫn chỉ gửi đúng một link tới máy được chọn.
- **Hồ sơ Extended:** nạp, lưu và xuất file ở nền; lấy bản chụp giá trị trên FX, cập nhật thông báo sau khi ghi xong. Ghi log khi kết thúc luồng tự động Shopee cũng không chặn UI.

Kiểm thử dùng ADB giả và ổ đĩa giả cố tình chờ: JavaFX vẫn xử lý heartbeat khi các việc đó chưa hoàn tất. Đã kiểm tra bấm trùng, callback khởi động, hủy xóa, xóa/chuyển/đổi tên trên thư mục fixture, metadata tên mới sau tải lại, link lưu liên tiếp và nạp/lưu hồ sơ thực tế trong cửa sổ Extended. Không xóa/chuyển backup thật trong phép thử. Các class đã qua JVM verifier và hồi quy một ô link Shopee.

Khởi động thật đã xác nhận API thiết bị đăng ký xong, log stderr rỗng và thread giao diện ở vòng lặp sự kiện, không chờ ADB hoặc file tại thời điểm lấy thread dump. Không chạy Change/format/restore để kiểm thử bản này. Đây là kiểm chứng các đường đã sửa, không khẳng định mọi plugin hoặc tác vụ Android đều không thể bị chậm.

`dist/BUILD.json` ghi hash, phạm vi JAR và trạng thái triển khai; `dist/TASK-TEST.log` chứa kết quả kiểm thử; `dist/RUNTIME.json` ghi kiểm tra sau khi mở tool. Các class khác, resource ROM, dữ liệu link/hồ sơ và helper danh bạ giữ nguyên. Bản trước sửa ở `data/app/backups/ui-tasks-<hash>.jar`; bản nền 1.1 đầu tiên nằm trong `work/before-8888955c9a0563e28e2be604194471340301129af808703e9eb52d7d0ae15042.jar`.

Build: `python tools/ui-tasks/build.py <JAR-nền-trước-vá>`. Script từ chối vá chồng vào JAR đã có UiTasks. Triển khai sau khi tác vụ kết thúc: `powershell -NoProfile -ExecutionPolicy Bypass -File tools/ui-tasks/Deploy.ps1 -Restart`.
