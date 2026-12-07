# Danh bạ giả sau mỗi lần Change

**Bản sửa nhãn ngày 22/10/2026 (helper v3):** số điện thoại dùng loại chuẩn Android `TYPE_MOBILE`, hiển thị “Di động” theo ngôn ngữ ứng dụng, không còn nhãn tùy chỉnh “OtisTX giả lập”. Tên và số vẫn được sinh ngẫu nhiên theo định dạng Việt Nam. Marker quản lý lô nằm trong dữ liệu nội bộ, không gắn vào tên hoặc nhãn số điện thoại. Bản sửa đã tích hợp vào JAR chính và cập nhật nhãn cho 30 liên hệ hiện có trên máy; tên, số, ID và marker lô được đối chiếu giữ nguyên. Kết quả riêng của lần sửa nằm tại `dist/LABEL-MIGRATION.json`; `dist/DEVICE-TESTS.json` là kiểm thử tạo/xóa lô của helper v2 trước đây.

Sau khi Change đã COMMIT_OK và Android được xác nhận BOOT_READY, tool **xóa toàn bộ danh bạ Android cũ rồi tạo ngẫu nhiên 30–50 liên hệ mới**. Tên Việt Nam được tạo ngẫu nhiên. Số gồm 10 chữ số, dùng các đầu số di động thực tế của Viettel, MobiFone và VinaPhone; không dùng đầu 000 nữa. Các dãy số được sinh ngẫu nhiên, không xác minh thuê bao hoặc chủ sở hữu.

Mỗi Change mới xóa mọi raw contact đang hoạt động trong Contacts Provider, bao gồm liên hệ nhập tay, liên hệ từ lô OtisTX trước và liên hệ khác mà provider cho phép xóa. Xóa danh bạ cũ và chèn lô mới nằm trong cùng một transaction; nếu transaction lỗi thì không áp dụng một phần. Lặp lại cùng mã tác vụ giữ nguyên lô để không nhân đôi khi retry. Sau khi ghi, tool kiểm tra tổng số raw contact bằng đúng số liên hệ mới.

Chức năng được nối vào cả Change thủ công và Change trong vòng tự động qua `RecoveryTransaction.bootReady`. Restore riêng, Change chưa commit hoặc chưa boot thành công không tạo liên hệ. Không thay đổi việc Format Data/khôi phục dữ liệu của quy trình Change gốc; chính bước Format Data vẫn có thể xóa danh bạ như trước.

Tool tự cài helper APK được đóng gói trong JAR, cấp quyền đọc/ghi danh bạ và gọi receiver sau Change. Helper không có quyền Internet; receiver yêu cầu quyền DUMP của shell/system. Các raw contact được tạo cục bộ, không gán tài khoản Google. Thiết bị có app khác được cấp quyền đọc danh bạ vẫn có thể đọc các liên hệ này theo quyền của app đó.

Log Change có `CONTACTS_OK count=... token=...` khi xác minh thành công. Nếu tạo danh bạ lỗi sau khi Change đã áp dụng, tool báo rõ lỗi danh bạ; không báo rằng cấu hình Change đã được hoàn tác.

Đã kiểm tra trên điện thoại: tạo mới, xóa lô trước và liên hệ kiểm tra không có marker, số không trùng trong lô, đúng định dạng/đầu số Việt Nam, retry không đổi raw-contact ID và tổng danh bạ chỉ còn lô mới. Đã kiểm tra hook trên JVM: chỉ chạy sau commit, một lần mỗi tác vụ, tách trạng thái các worker và báo lỗi. Không thực hiện một lượt Change/Format Data đầy đủ trong kiểm thử tính năng này.

Đầu số cấu hình: Viettel 032–039, 086, 096–098; MobiFone 070, 076–079, 089, 090, 093; VinaPhone 081–085, 088, 091, 094. Đối chiếu theo nguồn của [Viettel](https://098.viettel.vn/tin-tuc/chi-tiet/nhung-dieu-can-luu-y-khi-mua-sim-so-dep-viettel/12591760), [MobiFone](https://giaiphap.mobifone.vn/danh-sach-dau-so-tong-dai-di-dong-mobifone/) và [VNPT](https://vnpt.vn/tu-van/danh-sach-so-dien-thoai-dau-so-vinaphone-moi-nhat-2024).

Nguồn và công cụ build nằm cùng thư mục. `dist/BUILD.json` ghi hash trước/sau; `dist/DEVICE-TESTS.json` ghi kết quả trên máy. JAR trước cập nhật được sao lưu trong `data/app/backups/contacts-<hash>.jar`. Bản sửa View trước đó được giữ nguyên.

Build hiện dùng JAR đang triển khai làm đầu vào. Nếu đã có hook danh bạ thì chỉ cập nhật APK nhúng, giữ nguyên các lớp Java và bản sửa tương thích Change. `migrate_labels.py <serial>` cài helper mới rồi chỉ đổi nhãn cũ thuộc lô do helper tạo, không tạo lại danh bạ. `test_device.py <serial>` là kiểm thử thay toàn bộ danh bạ, chỉ chạy khi chủ động muốn xóa/tạo lại lô.
