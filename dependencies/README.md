# Dependency cho build

**Clone sạch để build Profile Core:** đặt `JAVA_HOME` cho JDK 11 rồi chạy `python build.py --target core --fetch-deps` ở gốc repo. Bootstrap lấy hai dependency đã ghim từ Maven Central/Google và kiểm SHA-256, không cần runtime/JAR OtisTX. Xem `docs/SOURCE-BUILD.md`. Importer bên dưới dành cho quy trình patch legacy hoặc chuẩn bị dependency offline.

Python 3.12+ và JDK 11 là điều kiện chạy bộ build trên Windows. Đặt `JAVA_HOME`, đưa `javac` vào PATH, hoặc dùng `--java-home` khi nhập dependency. Không có đường dẫn ổ D/JDK cá nhân trong script build.

`lock.json` ghim SHA-256 của từng file. Binary được nhập vào `dependencies/runtime-lib/`, `build-tools/`, `android-sdk/`; các thư mục này và `local.json` không đưa vào Git. `work/` chỉ chứa kết quả build/thử nghiệm. Bản phát hành Tool có thư viện runtime; các công cụ build và SDK cần có riêng.

Nhập toàn bộ bộ công cụ cục bộ đã được kiểm kê:

```powershell
python dependencies/import-local.py --runtime-root <thu-muc-tool> --build-tools <thu-muc-build-tools> --android-jar <android.jar-API35> --java-home <thu-muc-JDK11>
```

Chỉ build Profile Core thì nhập nhóm tối thiểu:

```powershell
python dependencies/import-local.py --group core --runtime-root <thu-muc-tool> --android-jar <android.jar-API35> --java-home <thu-muc-JDK11>
python platform/profile-core/build.py
```

SDK được ghim theo archive Google `platform-35-ext15_r01.zip`; provenance và hash có trong `lock.json`. Importer chỉ đọc/copy file cục bộ, kiểm toàn bộ nhóm trước khi ghi, không tự tải hoặc chạy phần mềm. File sai hash sẽ bị từ chối. Khi đổi phiên bản dependency phải rà soát và cập nhật lock trong cùng thay đổi source.

Các JAR nền trước vá và bộ ROM nền là đầu vào riêng của các bản vá cũ. Chúng không được sinh ra từ thư mục dependency và không được giả định có sẵn khi clone repository.
