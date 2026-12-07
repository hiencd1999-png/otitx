"""Capture View evidence without changing app data, ROM or device settings."""
from pathlib import Path
import json
import subprocess
import sys
from datetime import datetime, timezone

root = Path(__file__).resolve().parent.parent
adb = root / 'data/adb/adb.exe'
serial = sys.argv[1]
record = '--record' in sys.argv[2:]
out = root / 'data/extended/reports' / ('view-' + datetime.now().strftime('%Y%m%d-%H%M%S'))
out.mkdir(parents=True, exist_ok=False)

def capture(name, args):
    result = subprocess.run([str(adb), '-s', serial, *args], capture_output=True, timeout=40)
    (out / name).write_bytes(result.stdout)
    if result.stderr:
        (out / (name + '.stderr.txt')).write_bytes(result.stderr)
    if result.returncode:
        raise RuntimeError(result.stderr.decode('utf-8', errors='replace'))
    return result.stdout.decode('utf-8', errors='replace')

capture('window.txt', ['shell', 'dumpsys', 'window', 'windows'])
capture('surfaceflinger.txt', ['shell', 'dumpsys', 'SurfaceFlinger'])
screen = subprocess.run([str(adb), '-s', serial, 'exec-out', 'screencap', '-p'], capture_output=True, timeout=40)
valid_screen = screen.returncode == 0 and screen.stdout.startswith(b'\x89PNG\r\n\x1a\n')
if valid_screen:
    (out / 'adb-screen.png').write_bytes(screen.stdout)
else:
    (out / 'screencap-error.txt').write_text(
        f'Invalid PNG: exit={screen.returncode}, bytes={len(screen.stdout)}\n' + screen.stderr.decode('utf-8', errors='replace'), encoding='utf-8')
if record:
    args = [str(root / 'data/vysor/scrcpy.exe'), '-s', serial,
            '--no-playback', '--no-control', '--no-power-on', '--no-audio',
            '--max-size=1024', '--video-encoder=c2.android.avc.encoder',
            '--record=' + str(out / 'stream.mp4'), '--time-limit=4', '--verbosity=debug']
    video = subprocess.run(args, capture_output=True, timeout=30, cwd=root)
    (out / 'stream.stdout.log').write_bytes(video.stdout)
    (out / 'stream.stderr.log').write_bytes(video.stderr)
    capture('window-after.txt', ['shell', 'dumpsys', 'window', 'windows'])
    capture('surfaceflinger-after.txt', ['shell', 'dumpsys', 'SurfaceFlinger'])
capture('webview.txt', ['shell', 'dumpsys', 'webviewupdate'])
(out / 'capture.json').write_text(json.dumps({
    'captured_utc': datetime.now(timezone.utc).isoformat(),
    'adb_serial': serial,
    'method': 'adb exec-out screencap -p; dumpsys window/SurfaceFlinger/webviewupdate',
    'persistent_settings_modified': False,
    'temporary_scrcpy_server_may_be_refreshed': record,
    'valid_screenshot': valid_screen,
    'recorded_stream': record,
}, ensure_ascii=False, indent=2), encoding='utf-8')
print(out)
