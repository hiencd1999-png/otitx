# OtisTX starlte — Profile Core V1

Triển khai phần 1 và 2 của lộ trình: hợp đồng profile/capability cho S9 Exynos API 32 và lõi Java quản lý profile, snapshot, chuyển đổi theo reboot, Real Device fallback và phục hồi failed boot.

**Trạng thái: core được build và kiểm thử trên PC; adapter Android được kiểm tra biên dịch. Chưa tích hợp vào ROM, chưa build AOSP API 32, chưa nghiệm thu trên S9.** Cây source ROM/device/vendor/kernel khớp bản binary hiện tại chưa được cung cấp. JAR này là thư viện phát triển, không phải JAR thay thế tool PC hoặc ZIP để flash.

## Thành phần đã triển khai

| Thành phần | Chức năng |
| --- | --- |
| [Profile schema](contracts/device-profile.schema.json) | Metadata/version, target starlte và đủ 17 nhóm dữ liệu; API 32 cho baseline phát triển hiện tại |
| [Capability Matrix](contracts/capability-matrix.json) | 89 cặp logical property/source, capability hiện tại, mục tiêu, expected, comparison, evidence và integration status |
| [ROM inventory](contracts/rom-baseline-inventory.json) | SHA-256 JAR/ROM hiện có, payload liên quan và các đầu vào source/build còn thiếu |
| [Pending real baseline](contracts/starlte-baseline.pending.json) | Khung thu baseline thật; không bịa thông số OEM và không lấy dump đang có profile làm baseline thật |
| `Profile` | Parse giới hạn kích thước/độ sâu, từ chối duplicate key, kiểm schema/target, hash nội dung và dữ liệu bất biến |
| `Policy` | Trust/capability do ROM sở hữu; kiểm template, Build/fingerprint, OS/ABI và từng trường override |
| `ProfileDb` | Lưu nhiều ID/version, import/export bằng JSON đầy đủ, phiên bản cũ không bị ghi đè |
| `ProfileCore` | Một snapshot chung trong phiên; lưu lựa chọn cho lần khởi động sau, phục hồi và trạng thái riêng expected/observed |
| `ProfileResolver` | Consumer capture một view để toàn bộ lần đọc của một thao tác dùng cùng snapshot/version |
| `FileStore` | Single writer, atomic replacement, fsync file; dùng cho host tests |
| `AndroidStore` / `AndroidBootstrap` | Lưu bằng AtomicFile trong thư mục riêng, lifecycle entry point và fallback khi core không khởi động được |

## Build và kiểm thử

Từ bản clone sạch, cần Python 3.12+ và JDK 11 (`JAVA_HOME` hoặc `javac` trong PATH):

```powershell
python build.py --target core --fetch-deps
```

Lệnh này tải Gson/SDK đã ghim checksum từ nguồn chính thức rồi compile core và Android adapter, chạy kiểm thử và đóng gói. Không cần JAR ứng dụng, runtime, lịch sử vá hoặc dependency nhập tay. Lần sau chạy `python build.py --target core` để build offline. Xem [quy trình clone sạch](../../docs/SOURCE-BUILD.md).

`prepare_contracts.py` là công cụ tái tạo bằng chứng inventory khi có binary cục bộ; không phải bước bắt buộc khi build các contract đã commit.

Đầu ra:

- `dist/otistx-profile-core.jar`: thư viện core và adapter, chưa chứa Gson; dependency nằm trong `dependency-lock.json`.
- `dist/OtisTX-starlte-Profile-Core-DEV.zip`: mã nguồn, contract, tài liệu, JAR và bằng chứng build; dependency có thể được lấy bằng bootstrap đã ghim checksum, không phải gói cài ROM.
- [dist/BUILD.json](dist/BUILD.json): trạng thái build/test, giới hạn kiểm chứng và checksum source/dependency/artifact.
- [dist/TESTS.log](dist/TESTS.log): kết quả kiểm thử.

Các test kiểm parse/validation, catalog/version bất biến, A → B → A, rollback lựa chọn, Real Device fallback, Safe Mode latch, file/state hỏng, hash sai, lỗi ghi, lỗi import, restart DB thật, khóa single writer và consumer đồng thời. Fixture kiểm thử có dữ liệu tổng hợp đánh dấu TEST FIXTURE ONLY; không nằm trong JAR và không được đưa vào baseline sản xuất.

Adapter hiện compile với SDK API 35 đã có trong dự án; điều này không thay thế build platform API 32 hoặc test AtomicFile/SELinux trên điện thoại. `Android.bp` là đầu vào để tích hợp source; phải xác nhận dependency/module `gson` và build nó trong source tree thực tế.

## Vòng đời của core

1. Tạo `AtomicStore` với một owner duy nhất và nạp baseline/matrix từ nguồn ROM tin cậy.
2. Tạo `Policy`, `ProfileCore`, gọi `boot(forceSafeMode)` một lần.
3. `boot()` xác thực lựa chọn đã lưu, profile, hash và policy. Nó ghi boot-in-progress trước khi công bố snapshot.
4. Consumer dùng `ProfileResolver.capture()` và giữ view cho toàn bộ thao tác. Không tự đọc profile file.
5. Chỉ lifecycle của ROM gọi `bootCompleted(snapshot.bootSession)` sau khi boot và các provider bắt buộc đã sẵn sàng. Không cho Manager tự xác nhận bước này.
6. `requestActivation(reference)` lưu lựa chọn cho boot sau và trả `REBOOT_REQUIRED`; snapshot hiện tại không đổi. Mọi request thay đổi bị chặn trước khi boot đã được xác nhận.
7. `requestRealDeviceMode()` lưu lựa chọn NONE cho boot sau. `requestSafeMode()` lưu lựa chọn NONE và latch safe mode.
8. Nếu phiên trước không xác nhận boot hoàn tất, profile/state không đọc được hoặc không còn hợp lệ: dùng snapshot REAL_DEVICE, không có active profile, giữ safe mode qua các boot. Sau khi boot phục hồi thành công, yêu cầu Real Device Mode rồi reboot để bỏ latch; không tự bật lại profile lỗi.

`requestRollback()` đổi lựa chọn về profile thực sự dùng trong phiên hiện tại trước lần chuyển, không lấy một lựa chọn đang chờ reboot làm “profile trước”. Đây là rollback lựa chọn của core, chưa phải rollback toàn bộ provider/property của ROM cũ.

Mỗi snapshot có profile ID/version/hash, generation, policy hash và boot session riêng. Boot session là ID của phiên khởi tạo authority, chưa phải kernel boot ID; khi nối probe cần ghi thêm boot ID thực của hệ thống. Trạng thái core luôn ghi `CORE_ONLY_NOT_DEVICE_VERIFIED`.

## Capability, expected và giá trị thật

`snapshot.expected(path)` chỉ cung cấp giá trị mong đợi để đối chiếu. Provider dùng `resolverView.read(path, source, unmodifiedValue)` để lấy kết quả theo policy.

Chỉ cặp property/source có **VIRTUALIZED + DEVICE_VERIFIED trong policy do ROM sở hữu** mới trả override. Cặp PARTIAL/OBSERVE_ONLY/UNSUPPORTED hoặc chưa nghiệm thu sẽ gọi `unmodifiedValue`. Matrix giao kèm không có nguồn nào được thăng trạng thái DEVICE_VERIFIED: các phép đo lịch sử không được coi là bằng chứng integration của core mới.

**Real Device Mode hiện chỉ được đảm bảo ở ranh giới resolver này.** Hàm `unmodifiedValue` phải đọc hành vi thật, bỏ qua các hook cũ và cache đã bị thay. Còn các provider cũ tự đọc PchangerExtra/Identity thì chưa thể khẳng định cả điện thoại đã về chế độ thật. Đường phục hồi core cũng chưa cứu được lỗi boot xảy ra trước khi bootstrap được gọi hoặc do module ngoài core.

Baseline giao kèm có `verified_real_mode=false`, không có trusted template. Vì vậy core mặc định REAL_DEVICE và chặn activation sản xuất. Cần thu baseline thật có nguồn xác minh, xác nhận các provider đã được nối/bypass đúng rồi mới tạo trusted templates. Không đổi cờ thành true chỉ để bỏ qua điều kiện này.

## Giới hạn và phần nối vào ROM

Xem [ROM-INTEGRATION.md](ROM-INTEGRATION.md) và [V1-SCOPE.md](V1-SCOPE.md). Phần còn lại phụ thuộc source ROM khớp starlte: ProfileService lifecycle/Binder, quyền và SELinux, provider adapters, xử lý trường cache sớm, nền Real Device Mode thật và nghiệm thu boot. Manager APK thuộc bước phát triển tiếp theo.

## Quy trình build hiện tại

Các ghi chú triển khai ở trên mô tả bản phát hành lịch sử. Quy trình mới tách build khỏi triển khai; xem [hướng dẫn build và phát hành](../../docs/BUILD-AND-RELEASE.md). Dependency được nhập vào `dependencies/` theo lock; không lấy SDK hoặc thư viện từ cache `work/`.
