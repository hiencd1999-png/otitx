# Phạm vi đã chốt — OtisTX starlte V1 core

## Target

- Samsung Galaxy S9 Exynos, starlte, Exynos 9810, ARM64.
- Baseline triển khai đầu tiên là ROM API 32 hiện có. Không nhận profile yêu cầu SDK khác rồi coi đó là thay framework thực tế.
- Một profile logic duy nhất trong Profile Mode; không có lựa chọn profile theo app. Real Device Mode có active profile NONE.
- Tất cả thay đổi active mode/profile của core hiện yêu cầu reboot. Chưa công bố hot apply.

## Quyết định dữ liệu

- Profile có schema version và profile version riêng, tên/ID/timestamps/template và đủ nhóm Identity/Build/OS/Hardware/CPU/GPU/Memory/Storage/Display/Identifiers/Telephony/Wi-Fi/Bluetooth/Network/Locale/Timezone/System Metadata.
- Tên logical field dùng `group.field`. Đây là hợp đồng mới; chưa tự động import cấu hình Extended rời rạc thành một profile hoàn chỉnh.
- Mỗi field override phải có constraint từ template do ROM tin cậy quản lý. V1 core dùng ràng buộc bằng giá trị tham chiếu; rule engine tổng quát với range/severity thuộc bước mở rộng.
- `validation_status` từ file import chỉ là metadata. Activation luôn validate lại, không tin chữ VALID trong file.
- Android ID và các identifier phải phân loại theo phạm vi/quyền; không có một trường device_id chung. Hardware-backed identity không được ảo hóa bởi core.
- Dữ liệu động/region cần rule quan hệ và cảnh báo phù hợp; hiện chưa có provider nên không tuyên bố áp dụng chúng.
- Template không được tự nâng capability. Matrix do ROM sở hữu tách capability khỏi observed verdict.

## Các trạng thái không được nhập nhằng

| Khái niệm | Ý nghĩa |
| --- | --- |
| PROFILE snapshot | Core đã nạp một profile đã validate vào snapshot trong phiên này |
| Desired profile | Lựa chọn đã lưu cho lần reboot sau; không phải giá trị app hiện đang thấy |
| Device verified | Phải có probe và nghiệm thu provider trên ROM thật; core hiện không phát trạng thái này |
| REAL_DEVICE snapshot | Resolver không trả override; chưa chứng minh các hook bên ngoài resolver đã được tắt |
| Safe Mode của core | Không nạp profile, giữ latch phục hồi; chưa thay thế recovery/boot watchdog toàn ROM |
| OBSERVE_ONLY / REAL | Nguồn giữ dữ liệu thật; ghi rõ sai khác với profile nếu có, không tính là virtualized PASS |

## Gates trước khi tích hợp/phát hành ROM

1. **SOURCE:** có manifest/revision, framework/runtime source, device/vendor/kernel tree và build recipe đúng ROM S9. Bản clone Android 10 tham khảo không đáp ứng gate này.
2. **BASELINE:** có dump chưa bị các hook profile ảnh hưởng, thời điểm/boot ID/checksum/probe và quyền đọc rõ ràng. Baseline đang giao là PENDING.
3. **LIFECYCLE:** load authority trước khi consumer quan sát, xử lý cache sớm, chỉ xác nhận boot hoàn tất sau provider readiness.
4. **REAL/SAFE:** provider thật và optional hook được gate thống nhất; lỗi core có fallback; có đường recovery ngoài framework nếu lỗi xuất hiện quá sớm.
5. **DEVICE:** chạy A → B → A, lỗi gián đoạn, Real Device Mode và các chức năng camera/Wi-Fi/Bluetooth/SIM/calls/SMS/IMS/mobile data.

Build host thành công không tự đáp ứng năm gate này. Hiện source/build ROM và baseline thật vẫn còn thiếu; các phần code không phụ thuộc chúng đã được triển khai và kiểm thử.
