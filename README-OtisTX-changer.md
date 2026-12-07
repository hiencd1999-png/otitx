# OtisTX changer

**Bố cục dữ liệu hiện tại:** xem `docs/LOCAL-DATA.md`. Launcher đọc runtime ở ngoài source qua cấu hình cục bộ; các đường dẫn `data/`, `backup/`, cookie và báo cáo trong ghi chú lịch sử bên dưới được hiểu là đường dẫn bên trong runtime. Kiểm thử điện thoại đã tách vào `tests/device/` và mặc định chỉ xem trước.

**Phát hành riêng ngày 25/10/2026:** [Tool kèm Java](release/OtisTX-changer-1.1-Tool.zip) và [bộ cài ROM](release/OtisTX-S9-EXP1-ROM-Setup.zip). Hướng dẫn trong [release/README-PHAT-HANH.md](release/README-PHAT-HANH.md); kết quả kiểm tra và checksum trong `release/RELEASE.json`. Tạo lại bằng `python tools/package-release.py`.

Đã rà soát để dọn bản phát hành lặp, ROM trung gian và cache giải nén/build. Mã nguồn sửa lỗi, bằng chứng của báo cáo Shopee, cấu hình, lịch sử và backup cá nhân được giữ. Chi tiết file đã xóa nằm trong `release/CLEANUP.json`. Các thư mục giải nén/build có thể được tạo lại từ JAR, XAPK và script nguồn. Hai gói phát hành không chứa dữ liệu cá nhân.

**Sửa tác vụ nền — phiên bản 1.1:** Reload, đọc trạng thái thẻ máy, mở URL kéo thả, quét/đổi tên/chuyển/xóa backup, đọc/ghi link và file hồ sơ đã được tách khỏi luồng giao diện. Đã kiểm thử với ADB/ổ đĩa cố tình chậm, giữ hộp xác nhận xóa và kiểm tra khởi động thật. Xem [chi tiết](tools/ui-tasks/README.md).

**Phiên bản 1.1 — ngày 22/10/2026:** đã tắt cache bitmap toàn cửa sổ, dùng nền đặc và trình vẽ software cho giao diện Windows, sửa nền tối sau chữ và tooltip khi rê qua nút. Đã kiểm thử nhịp vẽ và nút Shopee; tool chính đã được cập nhật và mở lại. Xem [chi tiết](tools/ui-1.1/README.md).

**Mở link Shopee ngày 22/10/2026:** tab Change có một ô Link Shopee bên dưới thông tin thiết bị. Bấm biểu tượng Shopee màu cam ngay trên Wi-Fi của từng máy để mở đúng link đang nhập trong app Shopee. Link được tự lưu cho lần mở tool sau. Xem [chi tiết](tools/shopee-link/README.md).

**Sửa lỗi Change ngày 22/10/2026:** đã cập nhật kiểm tra tương thích để nhận services.jar Extended trước và sau bản vá View, khắc phục lỗi “Install matching Extended services first”. Đã áp dụng vào JAR chính và kiểm thử trên PC; chưa chạy lại trên điện thoại do ADB chưa có thiết bị. Xem [chi tiết](tools/change-fix/README.md).

**Bản sửa View ngày 21/10/2026:** đã cập nhật tool và cài bản vá ROM giới hạn cho cửa sổ `com.shopee.vn`. View giữ màn hình điện thoại bật, dùng serial hiện tại trong tiêu đề và lưu log tại `data/extended/logs/view/`. Nội dung Shopee có FLAG_SECURE được phép xuất trên View và ảnh chụp; chính sách quản trị thiết bị vẫn được giữ. Android đã boot và policy đã được kiểm tra trên máy; OTP/CAPTCHA sau vá chưa được đối chiếu trực tiếp. Bản sửa cũng đã được tích hợp vào bộ ROM cài đặt. Gói hoàn tác, log và kết quả kiểm tra nằm tại [tools/view-fix/dist](tools/view-fix/dist/README.md).

**Danh bạ sau Change:** sau khi Change commit và Android lên lại, tool xóa toàn bộ danh bạ Android cũ rồi tạo ngẫu nhiên 30–50 liên hệ mới. Tên Việt Nam và số 10 chữ số được sinh ngẫu nhiên theo đầu số di động Việt Nam; không dùng đầu `000`. Xem [chi tiết và kiểm chứng](tools/random-contacts/README.md).

**Options → Báo cáo áp hồ sơ…** xem kết quả riêng cho từng lần Change. Sau khi Android lên lại, tool đọc cấu hình, revision, phiên boot, property model, thông số WindowManager và danh sách khả năng hệ thống bằng tác vụ nền chỉ đọc. Chọn **Tải lại** để xem kết quả mới nhất. Không tạo ngược báo cáo đã xác minh cho những lần Change cũ.

Báo cáo chia từng mục thành **Đã xác minh**, **Giữ giá trị gốc***, **Không hỗ trợ**, **Chưa đủ bằng chứng**, luôn kèm lớp kiểm tra. “Giữ giá trị gốc” chỉ có nghĩa mục mô phỏng Extended đó tắt theo hồ sơ đọc lại; không xác nhận toàn bộ ROM nguyên bản. GPS Extended tắt vẫn không được tự coi là GPS gốc vì ROM còn hook tọa độ riêng. Các API ứng dụng chưa được đo sẽ giữ trạng thái chưa đủ bằng chứng; cấu hình khớp không đồng nghĩa GPU/GPS/RAM/CPU trong ứng dụng đã đổi. Báo cáo được lưu dưới dạng JSON và Markdown ở `data/extended/reports/profile-application/`; không gộp các mục chưa đo thành kết quả thành công toàn bộ.

Giao diện dùng logo O/quỹ đạo/điện thoại mới đồng bộ với bộ ROM: thanh đầu, biểu tượng cửa sổ, Hồ sơ Extended và cửa sổ Wi-Fi/Shopee. Tông màu navy–cyan; logo và sáu cỡ icon được đóng gói trong JAR, không phụ thuộc thư mục ảnh bên ngoài. Đóng rồi mở lại tool để nạp bản giao diện mới.

Mở `Mo-OtisTX-changer.cmd` để dùng tool chính. Trong tool chính, chọn **Options → Hồ sơ Extended…** để mở cấu hình.

**Options → Wi-Fi chung cho mọi máy…** mở giao diện cấu hình mạng chung. Thông tin mạng, tự kết nối và trạng thái được chia thành từng nhóm; nút Lưu và Lưu & kết nối nằm cố định bên dưới. Chuột phải nút Wi-Fi của từng máy để mở cấu hình riêng.

**Options → Tự động Shopee…** mở cửa sổ thiết lập thiết bị/số lượt bên trái, trạng thái và nhật ký bên phải. Nút Bắt đầu tự động và Yêu cầu dừng nằm cố định phía dưới. Có thể kéo vạch giữa để đổi độ rộng hai cột; phần thiết lập cuộn được khi cửa sổ nhỏ. Quy trình Change, Wi-Fi, Shopee và Full Backup vẫn dùng các xử lý gốc.

Bản này đổi tên hiển thị, logo OtisTX Orbit Blue, tiêu đề cửa sổ, thông báo và tên file hồ sơ xuất. JAR đang sử dụng là `data/app/OtisTX-changer.jar`. Cần Liberica JDK 11 Full theo đường dẫn trong các file mở tool.

Nhật ký Backup/Restore/Change và tự động Shopee hiển thị thương hiệu **OtisTX**. Các tên kỹ thuật trong phần log hiển thị được đổi cách trình bày; khi cần sao chép lệnh hoặc tra đường dẫn thật, dùng bản nguyên gốc cùng tên trong `data/extended/logs/_technical/`. Các lệnh thực thi, khóa ROM và nội dung archive backup không bị đổi bởi lớp hiển thị log.

`Thu-Thap-Thong-Tin-May.bat` mở công cụ thu thập thông tin thiết bị. Bộ cài ROM nằm tại `OtisTX-S9-EXP1/CaiDatSach.bat`; đọc hướng dẫn trong thư mục đó trước khi cài.

Giữ nguyên `data/`, `tools/`, `apk/`, `backup/`, cookie và cấu trúc bộ cài ROM. Thư mục `apk/` chứa gói gốc dùng khi tự cài ứng dụng. Cache APK giải nén có thể được tạo lại khi tool chạy. Lịch sử thao tác, cấu hình, dữ liệu model, Wi-Fi và backup người dùng được giữ nguyên.

Các đường dẫn hồ sơ trong ROM, khóa `ro.pchanger.*`, `pchanger.root`, tên lớp/thư viện và marker giao tiếp được giữ để tương thích với ROM và dữ liệu hiện có.

File build tạm, cache cũ, mã đóng gói thương hiệu, launcher cũ và bản sao trước chỉnh sửa đã chuyển ra `D:\OtisTX-LuuTru-DonDep-20261020-153000`. Thư mục lưu trữ giữ cấu trúc đường dẫn cũ để có thể khôi phục, bao gồm backup recovery gốc. Đây là thao tác chuyển file, chưa giải phóng dung lượng ổ đĩa.
