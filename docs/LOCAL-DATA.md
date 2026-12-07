# Tách mã nguồn và dữ liệu đang dùng

Mã nguồn chứa script, tài liệu, contract và tài nguyên giao diện. Runtime chứa JAR, ADB/thư viện, cấu hình, cookie, Wi-Fi, lịch sử, backup và báo cáo. Hai thư mục có thể được sao lưu và quản lý riêng.

Thứ tự tìm runtime:

1. Biến `OTISTX_RUNTIME_ROOT` nếu người dùng đặt.
2. File `runtime.local.json` tại gốc mã nguồn; file này bị Git bỏ qua.
3. Với ZIP Tool portable đã giải nén có `data/app/OtisTX-changer.jar`, giữ bố cục runtime hiện có.
4. Với source clone mới, dùng `%LOCALAPPDATA%/OtisTX`, không tự tạo dữ liệu riêng tư trong source.

Runtime cấu hình không được nằm trong thư mục source. Launcher đặt `pchanger.root`, `user.dir`, classpath, native path và log theo runtime. JAR hiện có được giữ nguyên. Các tiện ích thu báo cáo và kiểm thử thiết bị dùng cùng vị trí runtime.

## Di chuyển bộ dữ liệu cũ

```powershell
pwsh -NoProfile -File tools/Migrate-LocalData.ps1 -RuntimeRoot <thu-muc-cuc-bo-moi>
```

Mặc định chỉ xem kế hoạch. Thêm `-Apply` mới chuyển dữ liệu. Tool phải đóng; script không dừng process. Thư mục đích phải mới và nằm ngoài source. Script từ chối liên kết, kiểm tra đường dẫn, đối chiếu SHA-256 của mọi file sau khi chuyển, rồi mới ghi cấu hình runtime. Nếu có lỗi trong quá trình chuyển, các mục đã chuyển được đưa lại nguồn.

Phạm vi chuyển gồm `data`, `apk`, `backup`, `BaoCao-May`, cookie, thông tin máy, thư mục phát hành cũ, lịch sử `.local` và các `work/dist` cũ trong `tools`. Báo cáo cài ROM chuyển vào `<runtime>/reports/installer`. Bằng chứng/build cũ được giữ trong `<runtime>/legacy-builds/`, lịch sử source trong `<runtime>/source-history/`. Hai khóa ký helper cũ được giữ lại và sao chép vào `<runtime>/private/keys/` để không đổi danh tính ký khi build lại.

ROM gốc và các script/binary cài đặt không chứa dữ liệu làm việc vẫn ở vị trí bộ cài nguồn. Log của những lần cài mới luôn nằm ngoài source. Không cài hoặc flash điện thoại khi di chuyển.

File `<runtime>/migration.json` lưu đường dẫn, số byte và checksum để đối chiếu tại máy; không đưa lên GitHub. Không tạo junction trở lại source. Các thư mục `work/dist` mới của build PC vẫn là đầu ra tạm, bị Git bỏ qua; dữ liệu thu từ thiết bị và khóa ký được ghi vào runtime.

## Đóng gói và triển khai

`package-split-release.py` lấy payload Tool từ runtime, script/collector và bộ ROM từ checkout. Danh sách cho phép và kiểm checksum vẫn áp dụng. `--root` ghi đè vị trí payload cho một lần đóng gói.

`deploy-jar.py --runtime-root <runtime>` triển khai PC theo quy trình riêng như trước. Đọc `BUILD-AND-RELEASE.md` trước khi dùng `--apply`.
