"""Build a local privacy audit from DEX references, selected decompilation and ELF symbols."""
from pathlib import Path
from datetime import datetime, timezone
import collections
import csv
import hashlib
import json
import re
import struct
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
WORK = HERE / 'work'
OUT = HERE / 'dist'
SOURCES = WORK / 'selected-sources'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def jsonl(path):
    with path.open(encoding='utf-8') as stream:
        return [json.loads(line) for line in stream]


def elf_symbols(path):
    data = path.read_bytes()
    assert data[:4] == b'\x7fELF'
    endian = '<' if data[5] == 1 else '>'
    is64 = data[4] == 2
    if is64:
        offset = struct.unpack_from(endian + 'Q', data, 40)[0]
        entsize, count, names_index = struct.unpack_from(endian + 'HHH', data, 58)
        fmt = endian + 'IIQQQQIIQQ'
    else:
        offset = struct.unpack_from(endian + 'I', data, 32)[0]
        entsize, count, names_index = struct.unpack_from(endian + 'HHH', data, 46)
        fmt = endian + 'IIIIIIIIII'
    sections = [struct.unpack_from(fmt, data, offset + i * entsize) for i in range(count)]
    names_section = sections[names_index]
    names = data[names_section[4]:names_section[4] + names_section[5]]

    def string(blob, start):
        end = blob.find(b'\0', start)
        return blob[start:end if end >= 0 else len(blob)].decode('utf-8', errors='replace')

    imports, exports = [], []
    for section in sections:
        if string(names, section[0]) != '.dynsym':
            continue
        strings_section = sections[section[6]]
        strings = data[strings_section[4]:strings_section[4] + strings_section[5]]
        for pos in range(section[4], section[4] + section[5], section[9]):
            if is64:
                name, info, other, index, value, size = struct.unpack_from(endian + 'IBBHQQ', data, pos)
            else:
                name, value, size, info, other, index = struct.unpack_from(endian + 'IIIBBH', data, pos)
            text = string(strings, name)
            if not text:
                continue
            if index == 0:
                imports.append(text)
            elif text.startswith(('Java_', 'JNI_OnLoad')):
                exports.append(dict(name=text, address=hex(value)))
    return dict(architecture='ELF64' if is64 else 'ELF32', importedSymbols=sorted(set(imports)), jniExports=exports)


def main():
    OUT.mkdir(exist_ok=True)
    xapk = next((ROOT / 'apk').glob('Shopee*.xapk'))
    with zipfile.ZipFile(xapk) as archive:
        assert archive.testzip() is None
        manifest = json.loads(archive.read('manifest.json'))
        (OUT / 'xapk-manifest.json').write_text(json.dumps(manifest, ensure_ascii=True, indent=2) + '\n', encoding='utf-8')
    with zipfile.ZipFile(WORK / 'com.shopee.vn.apk') as apk:
        dex = [dict(name=info.filename, bytes=info.file_size, sha256=hashlib.sha256(apk.read(info)).hexdigest())
               for info in apk.infolist() if info.filename.endswith('.dex')]
    rows = jsonl(OUT / 'dex-methods.jsonl')
    category_counts = collections.Counter(call['category'] for row in rows for call in row['calls'])
    with (OUT / 'shell-calls.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['dex', 'method', 'instruction_code_unit_offset', 'invoked_api', 'string_literals_in_same_method_not_proven_arguments'])
        for row in rows:
            for call in row['calls']:
                if call['category'] == 'shell':
                    writer.writerow([row['dex'], row['method'], hex(call['offset']), call['reference'], json.dumps(row['strings'], ensure_ascii=True)])
    decoded = []
    for path in SOURCES.rglob('*.java'):
        for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            for match in re.finditer(r'vvvuvuvvu\.uvuuuwvvu\("([A-Fa-f0-9]+)", "([uvw]+)"\)', line):
                encoded, key = match.groups()
                value = bytes(byte ^ ord(key[i % len(key)]) for i, byte in enumerate(bytes.fromhex(encoded))).decode('utf-8', errors='replace')
                decoded.append(dict(file=path.relative_to(SOURCES).as_posix(), line=number, encoded=encoded, key=key, decoded=value))
    (OUT / 'decoded-source-strings.jsonl').write_text(''.join(json.dumps(value, ensure_ascii=True) + '\n' for value in decoded), encoding='utf-8')
    native = []
    for path in sorted((WORK / 'native').rglob('*.so')):
        native.append(dict(file=path.relative_to(WORK / 'native').as_posix(), sha256=sha(path), **elf_symbols(path)))
    (OUT / 'native-symbols.json').write_text(json.dumps(native, indent=2) + '\n', encoding='utf-8')
    searched = ['ro.boot.hardware', 'ro.hardware', 'ro.product.board', 'ro.soc.manufacturer', 'ro.boot.wb.snapQB',
                'gsm.version.ril-impl', 'dalvik.vm.isa.arm.variant', 'dalvik.vm.isa.arm64.variant',
                '/product/etc/otistx/wallpaper.png', '/product/etc/wallpaper.png']
    strings = {string['value'] for row in rows for string in row['strings']}
    strings.update(value['decoded'] for value in decoded)
    native_strings = jsonl(OUT / 'native-strings.jsonl')
    pools = jsonl(OUT / 'dex-specific-string-pool.jsonl')
    plain_matches = {key: dict(dexOrDecoded=any(key in value for value in strings), dexStringPoolMatches=[value for value in pools if value['key'] == key], armNativeStringMatches=[]) for key in searched}
    for path in sorted((WORK / 'native').rglob('*.so')):
        data = path.read_bytes()
        for key in searched:
            needle = key.encode('ascii'); offset = data.find(needle)
            while offset >= 0:
                plain_matches[key]['armNativeStringMatches'].append(dict(file=path.relative_to(WORK / 'native').as_posix(), offset=hex(offset)))
                offset = data.find(needle, offset + len(needle))
    (OUT / 'specific-keys.json').write_text(json.dumps(dict(scope='Selected literal keys searched through every DEX string pool and exact ASCII bytes of both ARM library sets, plus decoded literals in selected sources; absence is not proof of non-use', keys=plain_matches), indent=2) + '\n', encoding='utf-8')
    metadata = dict(capturedUtc=datetime.now(timezone.utc).isoformat(), package=manifest['package_name'],
                    versionName=manifest['version_name'], versionCode=manifest['version_code'],
                    xapk=str(xapk), xapkSha256=sha(xapk), baseApkSha256=sha(WORK / 'com.shopee.vn.apk'),
                    apkCount=len(manifest['split_apks']), dexCount=len(dex), dex=dex,
                    classDefinitions=114514, methodDefinitions=578046, relevantMethods=len(rows),
                    nativeLibrariesInspected=len(native), nativeArchitectures=['arm64-v8a', 'armeabi-v7a'],
                    javaSourcesSaved=len(list(SOURCES.rglob('*.java'))), smaliClassesSaved=len(list((WORK / 'smali').rglob('*.smali'))),
                    referenceCounts=dict(category_counts), runtimeObserved=False, phoneAccessed=False,
                    limits=['Static capability/reference analysis; not a trace of collection or transmission',
                            'Selected Java decompilation can contain reconstruction errors; critical methods also saved as smali',
                            'No full native control-flow decompilation or encrypted/dynamically loaded payload analysis',
                            'x86/x86_64 native code and JavaScript/Hermes business bundles not inspected'])
    (OUT / 'AUDIT.json').write_text(json.dumps(metadata, ensure_ascii=True, indent=2) + '\n', encoding='utf-8')

    def link(relative, needle):
        path = SOURCES / relative
        lines = path.read_text(encoding='utf-8').splitlines()
        number = next(i for i, line in enumerate(lines, 1) if needle in line)
        return f'[{relative}:{number}]({path.resolve().as_posix()}:{number})'

    kernel = link('com/shopee/libdeviceinfo/kernel/b.java', 'exec("uname -a")')
    hardware = link('com/shopee/sz/athena/athenaeulerkit/utils/HardwareUtils.java', 'exec("cat /proc/cpuinfo")')
    frequencies = link('com/shopee/sz/athena/athenaeulerkit/utils/HardwareUtils.java', 'exec("cat /sys/devices/system/cpu/cpu"')
    gpu = link('com/shopee/shpssdk/uuuvuvvww/vwuvuuuuv.java', 'glGetString(7936)')
    device = link('com/shopee/libdeviceinfo/common/v1/c.java', 'Build.HARDWARE')
    camera = link('com/shopee/shpssdk/uuuvuvvww/wuwvwwwwu.java', 'getCameraCharacteristics(str)')
    getprop = link('com/shopee/shpssdk/uuuvuvvww/wuwvwwwwu.java', 'exec(vvvuvuvvu.uvuuuwvvu("11130206041907"')
    decoder = link('com/shopee/shpssdk/wuwwwwuuu/vvvuvuvvu.java', 'bArr[i] = (byte)')
    sensor = link('com/shopee/shpssdk/uuuvuvvww/uuwvvwuww/wwwwwvwuv/wuvuuvuvu.java', 'int[] iArr = {1, 2, 4}')
    collector = link('com/shopee/shpssdk/uuuvuvvww/uuwvvwuww/wwwwwvwuv/uvuuvvwvu.java', 'String[] strArrUwvvvuwvv =')
    af_map = link('com/appsflyer/internal/AFa1zSDK$19360$4.java', 'dalvik.vm.isa.arm.variant')
    board_reader = link('com/shopee/sz/yasea/util/CPUFeatures.java', '"ro.product.board"')
    java_board = link('com/shopee/luban/module/devicelabel/business/a.java', 'System.getProperty("ro.product.board")')
    native_file = next(value for value in native if value['file'] == 'lib/arm64-v8a/libshpssdk.so')
    significant_imports = [value for value in native_file['importedSymbols'] if value.startswith(('__system_property', 'ASensor')) or value in ('uname', 'popen', 'syscall', 'getifaddrs')]
    report = f'''# Shopee Việt Nam 3.61.28 — phân tích tĩnh cách đọc thông tin máy

Đã phân tích XAPK do người dùng cung cấp: package `com.shopee.vn`, versionCode `36128`, versionName `3.61.28`, minSdk 21, targetSdk 35. AAPT trên base APK xác nhận cùng package/version; không xác nhận đây là bản tải trực tiếp từ Google Play. SHA-256 XAPK: `{metadata['xapkSha256']}`.

Phạm vi: 12 APK trong XAPK; 17 DEX của base APK được lập chỉ mục, 114.514 class definitions và 578.046 method definitions. Đã dịch ngược có chọn lọc {metadata['javaSourcesSaved']} lớp Java và lưu smali của {metadata['smaliClassesSaved']} lớp quan trọng. Native: {len(native)} thư viện của hai ABI ARM; đã kiểm symbol ELF và printable strings. Không chạy APK, không kết nối điện thoại, không sửa app/ROM và không quan sát lưu lượng mạng.

## Kết luận chính

App không chỉ đọc `Build.*` hoặc getprop. Trong gói có mã đọc thông tin máy qua Android API, Java file reads, process con chạy lệnh hệ thống và native code. Có các collector thuộc `com.shopee.libdeviceinfo`, `com.shopee.shpssdk`, phần hiệu năng Luban/Athena/video, tracker và SDK bên thứ ba. Sự tồn tại của lời gọi không chứng minh nó đã chạy trong một phiên cụ thể, đọc thành công, được gửi đi hay được dùng để ra quyết định tài khoản.

## Lệnh shell có bằng chứng trực tiếp

| Lệnh/mẫu lệnh | Vị trí và điều kiện quan sát trong mã | Phạm vi |
| --- | --- | --- |
| `uname -a` | `libdeviceinfo.kernel.b` constructor, nhánh `SDK_INT >= 26`; đọc output khi process kết thúc | Thông tin kernel đầy đủ |
| `cat /proc/version` | Cùng constructor, nhánh Android dưới API 26 | Kernel/compiler string |
| `cat /proc/cpuinfo` | `HardwareUtils.getCPUCoreCount()` và `getCPUModel()` | Đếm processor, tìm trường Hardware |
| `cat /sys/devices/system/cpu/cpu<N>/cpufreq/cpuinfo_max_freq` | `HardwareUtils.getCPUFreq(int)` | Xung tối đa từng nhân |
| `getprop` | Hàm SDK `wuwvwwwwu.vwuuvvwwu()`; giải hằng chuỗi từ hex/XOR | Lọc trạng thái dịch vụ, tối đa 3 tên phù hợp regex |
| `getprop ro.product.cpu.abi` | `com.shopee.luban.common.utils.device.b.e()` | Phát hiện ABI |
| `getprop <property>` | Các helper ROM/media nhận property từ caller; `MMPUtil` có caller truyền `ro.appsflyer.preinstall.path` rồi đọc file tại đường dẫn trả về | Không mặc định đây là collector hardware |
| `uptime` | Launch monitor, Luban CPU tracker, `SszThermalUtil` | Uptime/load/hiệu năng |
| `top -n 1`; `top -H -n 1 -o TID,%CPU` | Sargeras/editor và video thermal | CPU process/thread |
| `stat <path>` | Helper SDK, fallback sau `Os.stat(path).st_ino` | Inode của file được truyền vào |

Bằng chứng kernel: {kernel}. CPU: {hardware}. Xung: {frequencies}. `getprop` của SDK: {getprop}.

Chi tiết quan trọng: hàm `vwuuvvwwu()` không trả toàn bộ dump getprop. Nó lọc các dòng `init.svc.*` có ký tự hoa và trạng thái `stopped`, rồi lấy tối đa 3 tên; hằng regex sau giải được giữ nguyên trong decoded-source-strings. Không suy từ việc chạy `getprop` ra việc gửi mọi property lên máy chủ. Một nhánh callback ở `wvvvuwwu` gọi hàm này; phần native còn có mẫu riêng `getprop %s` chưa truy hết đường thực thi.

Ngoài ra có `ping`, `ping6`, traceroute, `logcat`, kiểm root bằng `which su`/`mount`, và một task tối ưu dex dùng `cmd package compile`. Chúng có mục đích khác nhau; không gom tất cả thành lệnh thu thập identity. Danh sách 49 callsites gọi `Runtime.exec`/`ProcessBuilder` nằm trong [shell-calls.csv](shell-calls.csv). Các literal trong cùng method ở CSV là context, không mặc định là argument của từng callsite.

## API đọc thông tin thiết bị

| Nhóm | Bằng chứng trong mã |
| --- | --- |
| Model/board/hardware/ABI | `Build.MANUFACTURER`, `MODEL`, `HARDWARE`, `PRODUCT`, `BRAND`, `TIME`, `SUPPORTED_ABIS`; lớp phát hiện emulator đọc thêm BOARD/FINGERPRINT/BOOTLOADER/SERIAL/HOST |
| Android ID | `Settings.Secure.getString(contentResolver, "android_id")` |
| Kernel Java | `System.getProperty("os.version")`, `System.getProperty("os.arch")`; được lưu riêng với kết quả lệnh `uname -a` dưới field `version2` trong kernel JSON |
| GPU | SDK tạo EGL display/context/pbuffer, gọi `GLES20.glGetString(7936/7937/7938)` = vendor/renderer/version |
| RAM/storage/display | `ActivityManager.getMemoryInfo`, `StatFs`, display size/density/refresh rate |
| Camera | `CameraManager.getCameraIdList/getCameraCharacteristics`, hướng lens, focal lengths, apertures và output sizes từ StreamConfigurationMap |
| Sensors | Collector SDK cấu hình type 1/2/4 = accelerometer/magnetic field/gyroscope; đọc tên sensor và đăng ký nhận event |
| Wi-Fi/Bluetooth/network | Connection info, MAC/SSID/BSSID, scan results, IP/network interfaces, proxy/VPN-related state; tùy permission/API/feature flag |
| SIM/telephony | Operator/country/network type, một số identifier/line-number getter trong gói; tồn tại lời gọi không đồng nghĩa Android sẽ cấp dữ liệu |
| App/package/advertising | Installed packages/apps, install metadata, feature checks, AdvertisingIdClient và app-set APIs |
| Pin | Broadcast `BATTERY_CHANGED`: mức pin, nhiệt độ, trạng thái sạc/nguồn |

Model/hardware: {device}. GPU: {gpu}. Camera: {camera}. Sensors: {sensor}. Collector SDK có nhánh ghép GPU/camera/Wi-Fi vào kho dữ liệu nội bộ: {collector}. Chưa truy hoàn chỉnh từ mọi field đến request mạng.

Trong **hàm GPU SDK đã đọc**, chỉ xác nhận ba chuỗi vendor/renderer/version. Chưa có bằng chứng từ hàm này rằng SDK kiểm `GL_EXTENSIONS`, benchmark GPU hoặc so extension với model. Không dùng nhận xét về extension Mali từ probe trước để tự khẳng định Shopee thực hiện phép so sánh đó.

## Native: cần phân biệt import/chuỗi với lời gọi đã chạy

`lib/arm64-v8a/libshpssdk.so` có imported symbols:

```text
{chr(10).join(significant_imports)}
```

Trong cùng file có chuỗi `getprop %s` tại file offset `0x4f7a63`, `/proc/self/maps` tại `0x4f7a7e`, `ro.product.model` tại `0x50026a`, `ro.product.cpu.abi` tại `0x500299`. Đây là file offset của chuỗi, không phải địa chỉ hàm hay kết luận argument đã đi tới syscall.

Java bridge `com.shopee.shpssdk.wvvvuwwu` nạp `shpssdk` và khai báo native methods. Điều này liên kết SDK Java với thư viện; imported symbol chứng minh khả năng liên kết, chưa chứng minh một import được gọi trong mọi phiên. Các thư viện media/ML khác cũng có đường dẫn CPU và syscall phục vụ tối ưu hiệu năng; không tự coi chúng là SDK chống gian lận.

[native-symbols.json](native-symbols.json) lưu danh sách import ELF và JNI exports cho cả hai ABI ARM. [native-strings.jsonl](native-strings.jsonl) lưu chuỗi liên quan cùng offset. Chưa dịch ngược đầy đủ control flow native, thuật toán thu thập hoặc dữ liệu mã hóa bên trong `libshpssdk.so`.

## Chuỗi bị làm rối và các key bạn đang quan tâm

Đã xác minh helper giải chuỗi thực hiện hex-decode rồi XOR với key lặp lại: {decoder}. Script phân tích chỉ tái tạo phép tính với hằng literal, không chạy SDK/app. Có {len(decoded)} vị trí giải literal trong các lớp Java đã chọn; [decoded-source-strings.jsonl](decoded-source-strings.jsonl) lưu file/dòng/đầu vào/đầu ra.

Các literal xác định được gồm `ro.serialno`, `ro.build.fingerprint`, `ro.debuggable`, `android.os.SystemProperties`, `android_id`, `/proc/net/unix` và `/sys/devices/system/cpu/`. Một số nằm trong nhánh reflection hoặc fallback nên chỉ scan tên method API sẽ bỏ sót.

Các key trùng trực tiếp với dump bạn đang đánh giá:

| Key | Bằng chứng cụ thể | Mức kết luận |
| --- | --- | --- |
| `dalvik.vm.isa.arm.variant`, `dalvik.vm.isa.arm64.variant`, `ro.hardware` | Có trong bảng key của lớp SDK AppsFlyer `AFa1zSDK$19360$4` | Xác nhận danh sách key tồn tại trong gói; chưa truy hoàn chỉnh caller đọc bảng này |
| `ro.product.board`, `ro.board.platform`, `ro.soc.model`, `ro.mediatek.platform` | `CPUFeatures.getCPUModel()` và helper live sử dụng reflection `android.os.SystemProperties.get` theo các nhánh/fallback | Có mã gọi getter; không phải luôn đọc mọi key |
| `ro.product.board` trong Luban | `System.getProperty("ro.product.board")` | Đây là Java system property; không tự coi tương đương Android SystemProperties/getprop |
| `ro.boot.hardware`, `ro.soc.manufacturer`, `ro.boot.wb.snapQB`, `gsm.version.ril-impl`, hai đường dẫn wallpaper | Không thấy literal tương ứng trong phạm vi tra cứu đã lập chỉ mục | Chưa chứng minh có/không đọc ở native/dynamic code |

Bảng AppsFlyer: {af_map}. Getter board của module media: {board_reader}. Java property trong Luban: {java_board}.

Chi tiết từng key nằm trong [specific-keys.json](specific-keys.json). Không tìm thấy literal không chứng minh không đọc: có thể dùng Build field, dynamic property argument, mã native/JS hoặc chuỗi được dựng lúc chạy. Ngược lại, không có căn cứ để nói Shopee chắc chắn kiểm tất cả key của dump bạn gửi.

## Có thể kết luận gì về máy của bạn?

Đã xác nhận **gói này chứa các cách đọc có thể trả về thông tin ở những lớp khác nhau**. Ví dụ, kernel collector lưu `os.version` và output của process `uname` riêng; CPU utility chạy `cat` trong process con; SDK GPU đọc API EGL/GLES. Nhưng chưa có trace runtime của chính Shopee trên máy bạn, nên chưa thể nói nhánh nào đã chạy, giá trị thực thu được, payload nào được gửi hoặc nguyên nhân ứng dụng từ chối/chấp nhận một phiên.

Các phép đo API bằng app probe trước đây không thay thế trace của Shopee. Cấu hình từ xa, permission, version Android, SDK initialization, nhánh chức năng, native/JS và server-side processing đều có thể thay đổi phạm vi thực tế.

## Artifact và giới hạn

- [AUDIT.json](AUDIT.json): version, hash XAPK/base APK/DEX, thống kê và phạm vi.
- [dex-methods.jsonl](dex-methods.jsonl): method signature, DEX, call reference và offset tính bằng code units.
- [native-methods.jsonl](native-methods.jsonl): khai báo native trong DEX; có cả stub/framework declaration, không mặc định tất cả là native Shopee.
- `../work/selected-sources/`: Java dịch ngược có chọn lọc. JADX có cảnh báo/lỗi dựng lại một số method; không dùng mã Java này để build lại app.
- `../work/smali/`: 11 lớp bytecode quan trọng, có code offsets để kiểm chứng lời gọi.
- [EVIDENCE-SHA256.json](EVIDENCE-SHA256.json): checksum bằng chứng và công cụ phân tích.

Không phân tích nội dung native x86/x86_64, không truy hết JS/Hermes bundles, dynamic loading, network encryption hoặc server logic. Kết quả này là phân tích quyền riêng tư/khả năng đọc dữ liệu trong mã; không sửa APK, không vô hiệu hóa kiểm tra và không chứng nhận profile giả vượt qua cơ chế nhận diện.
'''
    (OUT / 'REPORT.md').write_text(report, encoding='utf-8')
    files = list(SOURCES.rglob('*.java')) + list((WORK / 'smali').rglob('*.smali')) + [path for path in OUT.iterdir() if path.is_file() and path.name not in ('EVIDENCE-SHA256.json', 'Shopee-3.61.28-static-audit.zip')]
    evidence = {path.relative_to(HERE).as_posix(): sha(path) for path in files}
    evidence['work/jadx/lib/jadx-1.5.6-all.jar'] = sha(WORK / 'jadx/lib/jadx-1.5.6-all.jar')
    (OUT / 'EVIDENCE-SHA256.json').write_text(json.dumps(evidence, indent=2) + '\n', encoding='utf-8')
    with zipfile.ZipFile(OUT / 'Shopee-3.61.28-static-audit.zip', 'w', zipfile.ZIP_DEFLATED) as package:
        for path in [*files, OUT / 'EVIDENCE-SHA256.json']:
            package.write(path, path.relative_to(HERE).as_posix())
    print(json.dumps(dict(report=str(OUT / 'REPORT.md'), sources=metadata['javaSourcesSaved'], armLibraries=len(native), decodedConstants=len(decoded), shellCallsites=category_counts['shell'], bundleBytes=(OUT / 'Shopee-3.61.28-static-audit.zip').stat().st_size), indent=2))


if __name__ == '__main__':
    main()
