# Kiểm thử thiết bị — chạy có chủ đích

Nhóm này tách khỏi `python -m unittest discover -s tests`. Không có file `test_*.py` và không có `__init__.py` để phép quét mặc định không chạy các tác vụ thiết bị. Import các implementation không gọi ADB, cài ứng dụng hoặc tạo báo cáo.

Runner mặc định chỉ in kế hoạch; không tự chọn serial, không tìm điện thoại để chạy:

```powershell
python tests/device/run-device.py contacts-reset
python tests/device/run-device.py view-inspect --serial <serial>
```

Thêm `--run` mới thực thi. Các kiểm tra cài ứng dụng, mở app hoặc tạo server scrcpy tạm thời còn yêu cầu `--allow-device-changes`. `contacts-reset` thay thế TOÀN BỘ danh bạ và cần thêm `--allow-contact-reset`. Chỉ dùng phép thử này trên thiết bị thử nghiệm có danh bạ dùng cho kiểm thử; không có cơ chế tự sao lưu/khôi phục danh bạ điện thoại trong phép thử cũ.

| Tên | Hành vi | Cờ cần ngoài `--serial` |
| --- | --- | --- |
| `view-inspect` | Đọc chẩn đoán màn hình và chụp ảnh | `--run` |
| `view-record` | Chạy server scrcpy tạm và ghi hình | `--run --allow-device-changes` |
| `observe-launch` | Mở app và thu log cục bộ; không attach process | `--run --allow-device-changes` |
| `measure-profile` | Cài/chạy/gỡ probe riêng | `--run --allow-device-changes` |
| `contacts-labels` | Cài helper và chuẩn hóa nhãn liên hệ do tool tạo | `--run --allow-device-changes` |
| `contacts-reset` | Xóa danh bạ cũ và tạo liên hệ tổng hợp | `--run --allow-device-changes --allow-contact-reset` |

Báo cáo nằm trong `<runtime>/reports/device-tests/`, ngoài mã nguồn. Có thể chọn runtime bằng `--runtime-root`; mặc định đọc `runtime.local.json` hoặc `OTISTX_RUNTIME_ROOT`. Cờ cho phép phải xuất hiện trên lệnh đang chạy, không được kế thừa qua biến môi trường.

Các đường gọi Python cũ trong `tools/` đã thành thông báo chuyển sang runner; không thực thi tác vụ. Ba entry point Java cũ (`ContactsLiveTest`, `ViewLaunchProbe`, `LiveOpen`) cũng kiểm cờ cho phép trước khi khởi tạo kết nối thiết bị. Không đưa các class live này vào bộ kiểm thử PC.

`measure_profile.py --self-test` và `--score-only` vẫn là kiểm tra dữ liệu offline, không cần điện thoại.
