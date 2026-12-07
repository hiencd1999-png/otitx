from pathlib import Path
import sys
CODE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(CODE_ROOT / 'tools'))
from device_support import context
from runtime_support import runtime_root, archived_input
"""Record simultaneous read-only scrcpy streams to compare hardware/software encoders."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import subprocess
import sys

root = adb = serial = out = None
max_size = '1024'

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

def main():
    global root, adb, serial, out
    ctx = context('view-record')
    if ctx is None:
        return
    root, adb, serial = ctx.runtime, ctx.adb, ctx.serial
    out = ctx.output / datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    out.mkdir(parents=True, exist_ok=False)
    state('window-before.txt')
    with ThreadPoolExecutor(max_workers=2) as pool:
        print(list(pool.map(record, [('hardware', 'OMX.Exynos.AVC.Encoder'), ('software', 'c2.android.avc.encoder')])))
    state('window-after.txt')
    print(out)


if __name__ == '__main__':
    main()
