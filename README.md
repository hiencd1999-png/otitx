# OtisTX changer

Ma nguon cac ban sua OtisTX changer 1.1, Profile Core, nghien cuu Android va bo cai Galaxy S9 Exynos (starlte).

## Tai bo chay

Hai goi doc lap nam trong [Releases](https://github.com/hiencd1999-png/otitx/releases):

- `OtisTX-changer-1.1-Tool.zip`: tool PC kem Java, ADB va thu vien. Giai nen roi mo `Mo-OtisTX-changer.cmd`.
- `OtisTX-S9-EXP1-ROM-Setup.zip`: bo cai ROM. Doc huong dan trong ZIP truoc khi cai; cai sach xoa du lieu dien thoai.

Ban clone Git la cay ma nguon, khong kem runtime, ROM, APK ung dung, thu vien build ben ngoai hay trang thai may ca nhan. De chay tool, dung ZIP phat hanh. Dependency build được ghim checksum và nhập riêng theo dependencies/README.md. Build, triển khai và đóng gói là các lệnh riêng; xem docs/BUILD-AND-RELEASE.md. Repository khong phai toan bo source ROM AOSP.

## Cau truc

- `tools/`: ma Java/Python/PowerShell cho cac ban sua, kiem thu va dong goi.
- `platform/profile-core/`: core, Android adapter, contracts va tests; chua nghiem thu tren dien thoai.
- `research/`: tai lieu va source nghien cuu.
- `OtisTX-S9-EXP1/`: script cai dat, huong dan va tai nguyen thuong hieu.
- `README-OtisTX-changer.md`: ghi chu van hanh va lich su cu; duong dan cuc bo trong tai lieu co the khong nam trong ban clone.

Cookie, Wi-Fi, danh ba, lich su, bao cao thiet bi, backup dien thoai va cache khong duoc dua len GitHub. Chung van duoc giu tren may, ngoai cache Python va ket qua test Profile Core co the tao lai da duoc don. Xem `GITHUB-CLEANUP.json` de biet pham vi.

## Build và phát hành

Build độc lập từ clone sạch hiện có cho **Profile Core**: `python build.py --target core --fetch-deps` (Git, Python 3.12+, JDK 11). Xem [build từ source và giới hạn desktop/ROM](docs/SOURCE-BUILD.md). `python build.py --status` hiển thị source còn thiếu; build đầy đủ Tool/ROM sẽ dừng rõ ràng thay vì dùng JAR/ROM nền.

Xem [hướng dẫn build, triển khai và đóng gói](docs/BUILD-AND-RELEASE.md) cùng [cách chuẩn bị dependency](dependencies/README.md). Đóng gói dùng danh sách từng file trong `release-inputs.json`, có chế độ `--plan` để kiểm tra trước. Các builder Backup/Change/Properties/Metadata chỉ tạo đầu ra trong `dist`; triển khai PC dùng `tools/deploy-jar.py` và chỉ ghi khi có `--apply`.

## Dữ liệu và kiểm thử thiết bị

[Dữ liệu đang dùng nằm ngoài mã nguồn](docs/LOCAL-DATA.md), được chọn qua cấu hình cục bộ không đưa vào Git. Kiểm thử thiết bị nằm trong [tests/device](tests/device/README.md): mặc định xem trước, yêu cầu serial rõ ràng và cờ cho phép trước khi thay đổi thiết bị. Kiểm thử PC không gọi ADB hoặc chạy phép thử danh bạ thật.
