# Build, triển khai và đóng gói

## Chuẩn bị

Đường build từ source mới nằm tại `build.py`; xem `SOURCE-BUILD.md`. Hiện target `core` build độc lập từ clone sạch. Các hướng dẫn bản vá legacy bên dưới vẫn cần baseline binary rõ ràng và không được xem là build ứng dụng/ROM hoàn chỉnh từ source.

Đọc `dependencies/README.md` và nhập dependency đã ghim checksum. Các bản vá cũ cần đúng JAR/ROM nền trước vá; repository chưa có toàn bộ source gốc để dựng lại tool và ROM từ đầu.

## Build chỉ tạo đầu ra

Các builder Backup, Change, ROM properties và profile metadata nhận `--source <JAR-nền-trước-vá>`. Đầu ra nằm trong `tools/<module>/dist/`, báo cáo có `deployed=false`, `staged=false`. Build không tạo pending update, không thay JAR đang chạy hoặc manifest runtime.

```powershell
python tools/backup-fix/build.py --source <JAR-nen>
python tools/change-fix/build.py --source <JAR-nen>
python tools/rom-properties-fix/build.py --source <JAR-nen>
python tools/profile-metadata-fix/build_pc.py --source <JAR-nen>
```

Metadata PC vẫn yêu cầu báo cáo properties-fix có hash khớp đầu vào; bản properties chỉ cần build và kiểm thử xong, không cần cài lên runtime. Các kiểm thử Java cũ có thể cần class thử nghiệm đã build ở module trước; dependency bên ngoài đã được tách khỏi cache.

Metadata ROM nhận `--bundle <bo-cai-nen-truoc-va>`; tạo bộ cài riêng trong `tools/profile-metadata-fix/dist/rom-bundle/`. Thư mục đầu ra phải mới. Không ghi đè ROM/bộ cài gốc; `ROOT-SHA256SUMS.json` được xuất trong dist để đối chiếu. Chưa cung cấp lệnh tự triển khai bundle ROM này.

## Triển khai PC là bước riêng

Xem trước và xác minh, chưa ghi dữ liệu:

```powershell
python tools/deploy-jar.py --build-report tools/backup-fix/dist/BUILD.json --runtime-root <thu-muc-tool-dang-dung>
```

Thêm `--apply` mới triển khai. Script kiểm hash đầu vào/đầu ra, cấu trúc JAR, manifest và trạng thái tool; tool đang mở sẽ chặn triển khai. Bản cũ được lưu trong `data/app/backups/`. Nếu cập nhật manifest thất bại, JAR và manifest được phục hồi. Không gọi ADB, không dừng process, không thay ROM điện thoại.

Các lệnh `Deploy.ps1`, `Apply-Patch.ps1`, `integrate_rom.py` cũ là thao tác triển khai/tích hợp có chủ đích, không phải lệnh build. Không gọi chúng từ quy trình kiểm thử PC.

## Đóng gói theo danh sách rõ ràng

`release-inputs.json` liệt kê từng file Tool/ROM được phép đóng gói và SHA-256 của ba APK/XAPK gốc. Thêm file vào thư mục `apk/`, kể cả thư mục audit hoặc log, không tự làm nó xuất hiện trong bản phát hành. Cần sửa manifest có chủ đích khi bổ sung ứng dụng.

```powershell
python tools/package-split-release.py --plan --root <thu-muc-du-lieu-tool-va-ROM>
python tools/package-split-release.py --root <thu-muc-du-lieu-tool-va-ROM>
```

`--plan` kiểm đường dẫn, file thiếu, file trùng, dữ liệu riêng tư và hash APK trước khi tạo staging. Bỏ `--plan` mới tạo ZIP trong `release/` của checkout; kiểm checksum runtime/ROM, CRC, manifest và bộ cài sau giải nén. Không phụ thuộc báo cáo build cũ có trạng thái deployed. Các script launcher/collector được lấy từ checkout đang đóng gói.

## Kiểm thử

```powershell
python -m unittest discover -s tests -v
python platform/profile-core/build.py
```

Lệnh unittest chỉ dùng fixture cục bộ. Kiểm thử điện thoại nằm trong `tests/device/`, chỉ chạy qua runner với serial và các cờ cho phép riêng. Mặc định runner chỉ in kế hoạch; xem `tests/device/README.md`.

## Dữ liệu cục bộ

Xem `LOCAL-DATA.md` để di chuyển runtime và dữ liệu cá nhân ra ngoài checkout. Launcher và đóng gói đọc `runtime.local.json` (bị Git bỏ qua); lịch sử build và bằng chứng thiết bị cũ nằm trong archive runtime. Khóa ký helper được giữ ngoài source để build lại vẫn dùng đúng khóa cũ.
