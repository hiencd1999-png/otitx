# Phân tích tĩnh Shopee Việt Nam 3.61.28

Đã có [kết quả đo profile Xiaomi với 32 phép kiểm tra độc lập](dist/measurement-20261023-201323/REPORT.md): **26/32 khớp (81,25%)**, gồm API 24/24 và process con 2/8; hai mẫu giống nhau. Độ bao phủ 100% chỉ áp dụng bộ 32 mục đã chọn, không phải toàn bộ Shopee. [CSV](dist/measurement-20261023-201323/CHECKS.csv), [ZIP bằng chứng và source](dist/measurement-20261023-201323.zip). Đây là app đo riêng cùng targetSdk 35, chưa phải trace giá trị trong Shopee gốc.

Tái tạo bộ đo: `python tools/shopee-audit/build_measurement.py`, kiểm tra scoring bằng `python tools/shopee-audit/measure_profile.py --self-test`, rồi chạy `python tools/shopee-audit/measure_profile.py --serial <serial>`. Runner lưu 32 kỳ vọng trước khi mở app đo, lấy hai mẫu, xác nhận profile không đổi rồi gỡ đúng app đo mới cài. Dùng `report_measurement.py <thư-mục-phiên>` để tạo Markdown/CSV/ZIP. Build dùng SDK Platform 35 tải từ Google và kiểm checksum của repository; app không có INTERNET hay quyền Android được yêu cầu. Không chạy phép đo trong lúc đổi profile.

Đã bổ sung [quan sát khởi động trên máy thật](dist/runtime-20261023-194523/REPORT.md). `observe_launch.py` thu log UID, trạng thái process và profile trước/sau; `summarize_launch.py <thư-mục-phiên>` tổng hợp bằng chứng. Đây là quan sát thụ động, không phải trace giá trị API bên trong Shopee. Không chạy lại collector khi người dùng đang thao tác app; collector mặc định từ chối nếu app đã chạy.

Mở [báo cáo](dist/REPORT.md). [Gói bằng chứng ZIP](dist/Shopee-3.61.28-static-audit.zip) chứa báo cáo, index DEX/native, các lớp Java được dịch ngược có chọn lọc và smali. Không chứa APK gốc, JADX hay toàn bộ native libraries.

Input là XAPK người dùng cung cấp trong `apk/`. Đây là phân tích tĩnh cục bộ, không chạy ứng dụng hoặc truy cập điện thoại. Không sửa APK/ROM hay vô hiệu hóa kiểm tra.

## Tái tạo dữ liệu

- `extract_native.py`: giải nén các APK vào `work`, kiểm CRC XAPK, trích hai ABI ARM và lập index printable strings kèm offset/hash.
- `DexAudit.java`: dùng dexlib2 2.5.2 và Gson có sẵn để quét toàn bộ DEX trong base APK. Argument: base APK, output method JSONL, native declaration JSONL, class-index TSV. JSON lưu DEX, signature, reference và offset theo code units; không phải call trace runtime.
- `SelectedDecompile.java`: dùng JADX 1.5.6 tải từ GitHub chính thức để chỉ dịch các lớp trong file danh sách. Argument: APK/DEX, danh sách tên lớp mỗi dòng, thư mục output. Cần JDK 21; source tool nằm ở `work/jadx/SOURCE.json`.
- Các lớp quan trọng được đối chiếu bằng baksmali 2.5.2 với `--code-offsets --classes ...`, lưu ở `work/smali`.
- `summarize.py`: chạy sau khi có index và các source evidence; đọc ELF dynsym trực tiếp, giải literal hex/XOR đã xác minh từ helper SDK, tạo bảng lệnh/property, báo cáo, hash bằng chứng và ZIP.

`work/selected-classes.txt` là 123 lớp được chọn lần đầu; thêm helper giải chuỗi và bốn lớp chứa các key board/ART liên quan. Các method Java có cảnh báo decompiler phải được đối chiếu smali/DEX trước khi kết luận về luồng điều khiển. Không dùng source dịch ngược để build lại app.

Không phân tích hết native control flow, x86, JavaScript/Hermes hoặc dynamic code. Một lời gọi API, import ELF hoặc literal không chứng minh dữ liệu được đọc thành công hoặc gửi tới máy chủ.
