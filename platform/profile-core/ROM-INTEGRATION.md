# Hợp đồng tích hợp Profile Core vào ROM starlte

Đây là hướng dẫn nối source, không phải chỉ dẫn chạy hoặc flash gói binary hiện tại. Source tree khớp ROM chưa được xác lập; không chỉnh services.jar/framework.jar theo offset hoặc ghép binary chưa nghiệm thu.

## Đầu vào phải có

Manifest và revision của ROM nền API 32, source các sửa đổi framework/libcore/native hiện có, device/vendor/kernel tree starlte và toolchain/build recipe. Ghim checksum baseline binary theo `contracts/rom-baseline-inventory.json`; không suy từ checksum thành source provenance.

Đặt module core trong source tree và nối `otistx-profile-core` vào service sử dụng nó. `Android.bp` đang khai báo thư viện platform chưa cài độc lập, không tự thêm vào PRODUCT_PACKAGES hay thay bootclasspath. Kiểm lại tên/dependency Gson trong cây build thật.

## Authority và lifecycle

- Một ProfileService thuộc ROM sở hữu `AndroidBootstrap`, `AndroidStore`, `ProfileCore` và `ProfileResolver`; không tạo authority theo app/user.
- Store nằm trong vùng device-encrypted riêng của system, ví dụ `/data/system/otistx`, với owner system và mode 0700. File profile/state mode 0600. Gắn SELinux type/policy hẹp theo tree thật; không cho app đọc/ghi trực tiếp và không dùng permissive để vượt lỗi.
- Baseline/matrix/template là policy do ROM sở hữu. Không nhận các chuỗi policy do APK gửi để thay trust hoặc cấp DEVICE_VERIFIED.
- Khởi tạo authority trước provider consumption; gọi `AndroidBootstrap.start(...)` một lần. Khi bootstrap bị vô hiệu hóa, mọi adapter phải đi đường nguồn thật.
- `onBootCompleted()` chỉ được lifecycle nội bộ gọi sau provider readiness. Theo mô hình [AOSP SystemService](https://android.googlesource.com/platform/frameworks/base/+/2f463d4/services/core/java/com/android/server/SystemService.java), service có các callback start/boot phase; phải đối chiếu lại thứ tự và API trên revision API 32 thực tế.
- Các trường cache trước system_server/ở zygote như Build cần thiết kế khởi tạo phù hợp. Chỉ start ProfileService muộn không bảo đảm cache đã đổi. Phải xử lý load trước cache hoặc restart thành phần được kiểm chứng; chưa được công bố tính global nếu chưa xử lý điểm này.

## Đường dữ liệu provider

Một thao tác lấy một resolver view, rồi sử dụng view đó cho các field liên quan. Consumer không parse JSON hoặc tự nạp file profile. Qua process boundary cần giao thức snapshot/version rõ ràng; thư viện host không tự cung cấp Binder/JNI bridge.

Provider phải phân biệt expected metadata với giá trị thật. Callback nguồn thật cần bypass mọi legacy hook của chính nhóm đó. Đặc biệt không coi tắt GPS Extended là đã tắt hook tọa độ gốc. Các property được ghi lại vào phân vùng, cache dịch vụ và native libraries hiện tại phải được kiểm kê/migrate; không đổi driver/HAL chỉ để làm chuỗi tên khớp.

## Biên quản lý

ProfileService/Binder phải tự kiểm tra quyền cho mọi phương thức, không dựa vào UI. Chỉ Manager được platform ký/quyền signature được quản lý profile; app thường không được đổi active profile, xem identifier nhạy cảm hoặc tự xác nhận boot. Read API phục vụ provider phải giới hạn theo nhu cầu và tránh xuất cả profile nhạy cảm cho mọi UID.

Các thao tác ghi chạy tuần tự ngoài main thread; private store có khóa owner. Không cho caller chọn đường dẫn file tùy ý. Trạng thái gửi Manager phải phân biệt snapshot đang dùng, lựa chọn chờ reboot, boot readiness, safe latch và kết quả probe. Không gọi `bootCompleted()` cho mỗi lần Binder request.

## Real Device Mode và phục hồi

Real Device Mode phải gate toàn bộ provider đã đăng ký và legacy optional virtualization, không chỉ đặt active ID NONE. Kiểm tra provider trả hành vi thật so với baseline có nguồn xác minh.

Lõi lưu boot-in-progress trước khi công bố snapshot. Phiên không được xác nhận hoặc dữ liệu lỗi dẫn đến safe latch và profile NONE ở lần khởi tạo sau. Cần thêm đường recovery sớm trong ROM cho trường hợp system_server không tới bootstrap; nếu ProfileService lỗi ngay từ classloading, cơ chế Java bên trong service không thể tự cứu nó.

Chưa flash hoặc công bố Safe Mode toàn ROM trước khi kiểm thử nguồn/profile lỗi, mất điện/gián đoạn, storage error, boot watchdog và việc khôi phục chức năng điện thoại. Rollback lựa chọn của core không thay rollback mọi file/property/service của luồng Change cũ.
