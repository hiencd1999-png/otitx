"""Record simultaneous read-only scrcpy streams to compare hardware/software encoders."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import subprocess
import sys

root = Path(__file__).resolve().parent.parent
serial = sys.argv[1]
max_size = sys.argv[2] if len(sys.argv) > 2 else '1024'
out = root / 'data/extended/reports' / ('view-compare-' + datetime.now().strftime('%Y%m%d-%H%M%S'))
out.mkdir(parents=True, exist_ok=False)
adb = root / 'data/adb/adb.exe'

def state(name):
    r = subprocess.run([str(adb), '-s', serial, 'shell', 'dumpsys', 'window', 'windows'], capture_output=True, timeout=20)
    (out / name).write_bytes(r.stdout)

def record(item):
    label, encoder = item
    args = [str(root / 'data/vysor/scrcpy.exe'), '-s', serial, '--no-playback',
            '--no-control', '--no-power-on', '--no-audio', '--max-size=' + max_size,
            '--video-encoder=' + encoder, '--record=' + str(out / (label + '.mp4')),
            '--time-limit=5', '--verbosity=debug']
    r = subprocess.run(args, capture_output=True, timeout=30, cwd=root)
    (out / (label + '.stdout.log')).write_bytes(r.stdout)
    (out / (label + '.stderr.log')).write_bytes(r.stderr)
    return label, r.returncode

state('window-before.txt')
with ThreadPoolExecutor(max_workers=2) as pool:
    print(list(pool.map(record, [('hardware', 'OMX.Exynos.AVC.Encoder'), ('software', 'c2.android.avc.encoder')])))
state('window-after.txt')
print(out)
