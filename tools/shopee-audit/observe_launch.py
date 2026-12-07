"""Bounded, passive Shopee launch observation; no root, patching or return changes."""
import datetime as dt
import hashlib
import json
import pathlib
import subprocess
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / 'tools/shopee-audit/dist' / ('runtime-' + dt.datetime.now().strftime('%Y%m%d-%H%M%S'))
OUT.mkdir(parents=True, exist_ok=False)
SERIAL = 'e43b1e4daf9c78'
PACKAGE = 'com.shopee.vn'
BASE = ['adb', '-s', SERIAL]
records = []


def capture(name, args, timeout=15):
    try:
        r = subprocess.run(BASE + args, capture_output=True, timeout=timeout)
        text = r.stdout.decode('utf-8', errors='replace')
        error = r.stderr.decode('utf-8', errors='replace')
        (OUT / (name + '.txt')).write_text(text, encoding='utf-8')
        if error:
            (OUT / (name + '.stderr.txt')).write_text(error, encoding='utf-8')
        records.append(dict(name=name, arguments=args, exitCode=r.returncode))
        return text
    except subprocess.TimeoutExpired:
        records.append(dict(name=name, arguments=args, timedOut=True))
        return ''


print(str(OUT), flush=True)
meta = dict(startedUtc=dt.datetime.now(dt.timezone.utc).isoformat(), serial=SERIAL,
            package=PACKAGE, scope='Passive launch/log/process observation, not an in-process API trace',
            rootUsed=False, appModified=False, returnValuesModified=False,
            loginPerformed=False, networkPayloadCaptured=False)
info = capture('package', ['shell', 'dumpsys package ' + PACKAGE])
import re
uid = re.search(r'userId=(\d+)', info)
if not uid or 'versionName=3.61.28' not in info:
    raise RuntimeError('Expected installed package/version not verified')
uid = int(uid.group(1))
meta['uid'] = uid
capture('frida-environment', ['shell', 'id; command -v su; run-as com.shopee.vn id'])
keys = ['ro.product.model', 'ro.product.brand', 'ro.product.device', 'ro.board.platform',
        'ro.soc.manufacturer', 'ro.hardware', 'ro.boot.hardware', 'ro.product.board',
        'ro.hardware.egl', 'ro.hardware.vulkan', 'ro.build.fingerprint', 'ro.config.wallpaper']
capture('shell-properties-not-app-values', ['shell', '; '.join('echo ' + k + '=$(getprop ' + k + ')' for k in keys)])
capture('shell-kernel-not-app-values', ['shell', 'uname -a; cat /proc/cpuinfo'])
profile = capture('profile-before', ['shell', 'cat /system/Utils/PchangerExtra.properties'])
capture('selected-identity', ['shell', 'cat /system/etc/PchangerIdentity.properties'])
before = capture('pid-before', ['shell', 'pidof ' + PACKAGE]).strip()
meta['runningBefore'] = bool(before)
if before:
    raise RuntimeError('App already running; preserve it instead of force-stopping')

log_file = (OUT / 'app-logcat.txt').open('wb')
log_err = (OUT / 'app-logcat.stderr.txt').open('wb')
log = subprocess.Popen(BASE + ['logcat', '--uid=' + str(uid), '-v', 'threadtime', '-T', '1'],
                       stdout=log_file, stderr=log_err)
process_samples = []
try:
    meta['launchUtc'] = dt.datetime.now(dt.timezone.utc).isoformat()
    capture('launch', ['shell', 'am start -W -n com.shopee.vn/com.shopee.app.ui.home.HomeActivity_'], 40)
    print('Shopee launched; observing 45 seconds', flush=True)
    start = time.monotonic()
    for index in range(23):
        r = subprocess.run(BASE + ['shell', 'ps -A -o USER,PID,PPID,NAME,ARGS'],
                           capture_output=True, timeout=8)
        lines = r.stdout.decode('utf-8', errors='replace').splitlines()
        app_lines = [x for x in lines if PACKAGE in x or x.split()[:1] == ['u0_a' + str(uid - 10000)]]
        process_samples.append(dict(elapsedSeconds=round(time.monotonic() - start, 3), lines=app_lines))
        if index in (0, 11, 22):
            capture('pid-' + str(index), ['shell', 'pidof ' + PACKAGE])
            activity = capture('activity-' + str(index), ['shell', 'dumpsys activity activities'])
            # Retain activity diagnostics locally; never include account contents in the report.
        if index % 7 == 0:
            print('Observed', round(time.monotonic() - start), 'seconds', flush=True)
        delay = start + (index + 1) * 2 - time.monotonic()
        if index < 22 and delay > 0:
            time.sleep(delay)
    pid = capture('pid-after', ['shell', 'pidof ' + PACKAGE]).strip().split()
    if pid:
        capture('proc-status', ['shell', 'cat /proc/' + pid[0] + '/status'])
        capture('proc-maps-access', ['shell', 'head -n 3 /proc/' + pid[0] + '/maps'])
        try:
            code = ('import frida; d=frida.get_usb_device(timeout=3); '
                    'print(d.query_system_parameters()); '
                    's=d.attach(' + pid[0] + '); print("ATTACHED"); s.detach()')
            r = subprocess.run(['python', '-c', code], capture_output=True, timeout=12)
            (OUT / 'frida-attach-check.txt').write_bytes(r.stdout + r.stderr)
            meta['fridaAttachExitCode'] = r.returncode
        except subprocess.TimeoutExpired:
            meta['fridaAttachTimedOut'] = True
    shot = subprocess.run(BASE + ['exec-out', 'screencap', '-p'], capture_output=True, timeout=15)
    if shot.returncode == 0 and shot.stdout.startswith(b'\x89PNG'):
        (OUT / 'screen-after.png').write_bytes(shot.stdout)
finally:
    log.terminate()
    try:
        log.wait(timeout=5)
    except subprocess.TimeoutExpired:
        log.kill()
        log.wait()
    log_file.close()
    log_err.close()
    (OUT / 'process-samples.json').write_text(json.dumps(process_samples, ensure_ascii=False, indent=2), encoding='utf-8')
    after = capture('profile-after', ['shell', 'cat /system/Utils/PchangerExtra.properties'])
    meta['profileUnchanged'] = profile == after
    meta['endedUtc'] = dt.datetime.now(dt.timezone.utc).isoformat()
    meta['commands'] = records
    meta['apiValuesObservedInsideShopee'] = False
    (OUT / 'SESSION.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in OUT.iterdir() if p.is_file()}
    (OUT / 'SHA256.json').write_text(json.dumps(hashes, indent=2), encoding='utf-8')
print('Completed:', OUT, flush=True)
