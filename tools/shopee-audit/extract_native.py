"""Extract the user's local XAPK and inventory ARM native strings; never executes APK code."""
from pathlib import Path
import hashlib
import json
import re
import shutil
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
WORK, OUT = HERE / 'work', HERE / 'dist'
MATCH = re.compile(r'(?i)(/proc/|/sys/(?:devices|class)|/system/(?:build|bin|xbin)|ro\.(?:boot|hardware|board|product|soc)|getprop|cpuinfo|__system_property|glGetString|eglQueryString|uname|TracerPid|android_id|TelephonyManager|SensorManager|CameraManager|DeviceInfo|fingerprint|shopee.*(?:aegis|security)|popen|execve)')


def main():
    WORK.mkdir(exist_ok=True); OUT.mkdir(exist_ok=True)
    xapk = next((ROOT / 'apk').glob('Shopee*.xapk'))
    with zipfile.ZipFile(xapk) as archive:
        assert archive.testzip() is None
        for info in archive.infolist():
            if info.filename.endswith('.apk'):
                target = WORK / Path(info.filename).name
                with archive.open(info) as src, target.open('wb') as dst:
                    shutil.copyfileobj(src, dst)
    inventory, hits = [], []
    for name in ['com.shopee.vn.apk', 'config.arm64_v8a.apk', 'config.armeabi_v7a.apk']:
        with zipfile.ZipFile(WORK / name) as apk:
            for info in apk.infolist():
                if not info.filename.endswith('.so'):
                    continue
                parts = Path(info.filename).parts
                assert len(parts) == 3 and parts[0] == 'lib' and parts[1] in ('arm64-v8a', 'armeabi-v7a')
                data = apk.read(info)
                target = WORK / 'native' / info.filename
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                found = [dict(offset=hex(match.start()), text=match.group().decode('ascii'))
                         for match in re.finditer(rb'[\x20-\x7e]{5,}', data) if MATCH.search(match.group().decode('ascii'))]
                inventory.append(dict(apk=name, entry=info.filename, bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), matches=len(found)))
                hits.extend(dict(file=info.filename, **value) for value in found)
    (OUT / 'native-inventory.json').write_text(json.dumps(inventory, indent=2) + '\n', encoding='utf-8')
    (OUT / 'native-strings.jsonl').write_text(''.join(json.dumps(value, ensure_ascii=True) + '\n' for value in hits), encoding='utf-8')
    print(f'Inventoried {len(inventory)} ARM libraries and {len(hits)} matched native strings')


if __name__ == '__main__':
    main()
