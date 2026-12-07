# Build từ một bản clone sạch

## Phần đã có source để build độc lập

Profile Core và Android adapter có mã nguồn Java đầy đủ trong `platform/profile-core/`. Build này không đọc JAR ứng dụng đang chạy, lịch sử vá, runtime cục bộ, class đã compile trước hoặc báo cáo build cũ.

Điều kiện: Git, Python 3.12+ và JDK 11. Đặt `JAVA_HOME` hoặc đưa `javac` vào PATH.

```powershell
git clone <URL-repo>
cd otitx
python build.py --target core --fetch-deps
```

`--fetch-deps` chỉ lấy Gson 2.10.1 từ Maven Central và Android SDK 35 đã ghim từ Google. Mỗi JAR phải khớp kích thước và SHA-256 trong `dependencies/lock.json`; không tải JAR OtisTX hoặc dữ liệu runtime. Những lần sau có thể dùng `python build.py --target core` để build offline với dependency đã xác minh.

Đầu ra: `platform/profile-core/dist/otistx-profile-core.jar`, báo cáo, log và ZIP phát triển. Đây là thư viện phát triển; chưa phải Tool PC hoặc ROM cài lên điện thoại. Contract đã kiểm tra được commit sẵn; không cần chạy `prepare_contracts.py` vốn đọc inventory binary cục bộ để tái tạo bằng chứng.

## Kiểm chứng bản clone sạch

Sau khi commit các thay đổi:

```powershell
python tools/check-clean-clone.py --fetch-deps --java-home <JDK11>
```

Script clone commit hiện tại bằng Git vào thư mục mới, xác nhận không có runtime, dependency nhập tay hoặc đầu ra cũ; tải dependency đã ghim; build và kiểm thử. Sau đó xóa riêng các thư mục work/dist trong clone tạm, build lại offline và yêu cầu hai JAR có cùng SHA-256. Kết quả ở `build/CLEAN-CLONE.json`.

## Những target chưa thể dựng hoàn chỉnh từ source

```powershell
python build.py --status
```

`build-targets.json` liệt kê 136 tên lớp top-level của ứng dụng hiện có để đối chiếu. Kiểm tra nguồn tìm khai báo Java trong repository; bytecode, stub biên dịch và script sửa bytecode không được coi là source gốc của lớp đó. Danh sách còn thiếu nằm trong `docs/SOURCE-READINESS.json` và được tính lại bởi lệnh `--status`.

Phần desktop còn thiếu `HelloApplication`, nhiều lớp `com/package/...` và một số thành phần khác. Source mở rộng cục bộ được kiểm tra cũng không có khai báo của 86 lớp `com/package/...`; script cũ đọc `Pchanger-4.4.jar` rồi vá các lớp trong đó. Các patch generator vẫn cần nội dung phương thức gốc từ binary, nên không thể tự thay thế source bị thiếu.

ROM còn thiếu manifest/revision nền, source framework/native khớp binary, cây device/vendor/kernel và recipe platform hoàn chỉnh. Bộ cài và các bản vá không đủ để build lại ROM từ đầu.

Vì vậy `python build.py`, `--target all`, `--target desktop` hoặc `--target rom` sẽ dừng rõ ràng trước khi tải dependency/compile, không âm thầm ghép binary cũ hoặc xuất một file giả làm ứng dụng hoàn chỉnh. Muốn mở các target này cần bổ sung đúng source và recipe, hoặc thực hiện dự án khôi phục/viết lại phần còn thiếu rồi nghiệm thu chức năng.

Các script trong `tools/*/build*.py` giữ vai trò build bản vá legacy trên baseline binary có chủ đích. Chúng không phải đường build từ source của entry point mới.
