"""Two-sample measurement of a fixed 32-check profile contract in our own app.

This cannot attach to, inspect, or claim results for the original Shopee process.
"""
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from device_support import authorize
from runtime_support import archived_input
import collections
import datetime as dt
import hashlib
import json
import pathlib
import re
import subprocess
import time

ROOT = pathlib.Path(__file__).resolve().parent
PACKAGE = 'com.pchanger.measure'


def properties(raw):
    result = {}
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith(('#', '!')):
            continue
        key, separator, value = line.partition('=')
        if separator:
            result[key.strip()] = re.sub(r'\\(.)', r'\1', value.strip())
    return result


def contract(profile, identity):
    platform = identity['platform']
    if re.match(r'(?i)^mt\d', platform):
        vendor = 'MediaTek'
    elif re.match(r'(?i)^(sm|msm|sdm|apq)\d', platform):
        vendor = 'Qualcomm'
    elif re.match(r'(?i)^(samsung)?exynos\d', platform):
        vendor = 'Samsung'
    else:
        raise ValueError('No reviewed SoC vendor mapping for this platform')
    build = dict(BRAND=profile['hardware.brand'], MODEL=profile['hardware.model'],
                 MANUFACTURER=profile['hardware.brand'], DEVICE=profile['hardware.product'],
                 PRODUCT=profile['hardware.product'], BOARD=platform, HARDWARE=platform,
                 SOC_MODEL=platform, SOC_MANUFACTURER=vendor)
    props = {'ro.board.platform': platform, 'ro.product.board': platform, 'ro.hardware': platform,
             'ro.soc.model': platform, 'ro.soc.manufacturer': vendor}
    rows = []

    def add(name, group, source, field, expected):
        if expected is None or expected == '':
            raise ValueError('Missing expected value for ' + name)
        rows.append(dict(name=name, group=group, source=source, field=field, expected=expected))

    for field, value in build.items():
        add('Build.' + field, 'API', 'build', field, value)
    for field, value in props.items():
        add('SystemProperties.' + field, 'API', 'properties', field, value)
    for field in ('vendor', 'renderer', 'version'):
        add('GLES20.' + field, 'API', 'gpu', field, identity['gpu.' + field])
    for field in ('javaOsVersion', 'javaUnameRelease'):
        add(field, 'API', field, '', profile['kernel.release'])
    add('CPU.Java.identities', 'API', 'javaCpuInfo', '', profile['cpu.identities'].split(','))
    add('CPU.Java.maxFrequenciesKHz', 'API', 'javaFrequencies', '', [int(x) for x in profile['cpu.maxFrequenciesKHz'].split(',')])
    add('RAM.totalBytes', 'API', 'memoryTotalBytes', '', int(profile['memory.totalBytes']))
    add('Display.realSize', 'API', 'display', 'size', sorted([int(profile['display.width']), int(profile['display.height'])]))
    add('Display.dpi', 'API', 'display', 'dpi', int(profile['display.dpi']))
    for field, value in props.items():
        add('getprop.' + field, 'process', 'nativeProperties', field, value)
    add('uname.-r', 'process', 'nativeUnameRelease', '', profile['kernel.release'])
    add('CPU.cat.identities', 'process', 'nativeCpuInfo', '', profile['cpu.identities'].split(','))
    add('CPU.cat.maxFrequenciesKHz', 'process', 'nativeFrequencies', '', [int(x) for x in profile['cpu.maxFrequenciesKHz'].split(',')])
    assert len(rows) == 32
    assert collections.Counter(x['group'] for x in rows) == {'API': 24, 'process': 8}
    return rows


def read_api(value):
    if not isinstance(value, dict) or value.get('status') != 'observed' or 'value' not in value:
        raise ValueError(str(value))
    return value['value']


def read_command(value):
    if not isinstance(value, dict) or value.get('exitCode') != 0 or value.get('timedOut') or value.get('readError'):
        raise ValueError(str(value))
    if re.search(r'(?i)access denied|permission denied', value.get('stderr', '')):
        raise ValueError(value['stderr'])
    return value['stdout'].strip()


def cpu_ids(raw):
    identities = []
    for block in re.split(r'\n\s*\n', raw.strip()):
        data = {}
        for line in block.splitlines():
            key, separator, value = line.partition(':')
            if separator:
                data[key.strip()] = value.strip()
        if 'processor' not in data:
            continue
        implementer = format(int(data['CPU implementer'], 0), 'x')
        part = format(int(data['CPU part'], 0), '03x')
        variant = format(int(data['CPU variant'], 0), 'x')
        revision = str(int(data['CPU revision'], 0))
        identities.append(':'.join([implementer, part, variant, revision]))
    if not identities:
        raise ValueError('No complete CPU identities in successful read')
    return identities


def actual(sample, row):
    source, field = row['source'], row['field']
    value = sample[source]
    if source in ('build', 'properties'):
        return str(read_api(value[field])).strip()
    if source == 'gpu':
        return read_api(value)[field]
    if source == 'nativeProperties':
        return read_command(value[field])
    if source == 'nativeCpuInfo':
        return cpu_ids(read_command(value))
    if source == 'javaCpuInfo':
        return cpu_ids(read_api(value))
    if source in ('javaFrequencies', 'nativeFrequencies'):
        reader = read_api if source == 'javaFrequencies' else read_command
        if len(value) != 8:
            raise ValueError('Expected all 8 core frequencies')
        return [int(reader(x).strip()) for x in value]
    if source == 'nativeUnameRelease':
        return read_command(value)
    value = read_api(value)
    if source == 'display':
        return sorted([value['width'], value['height']]) if field == 'size' else value['dpi']
    return value.strip() if isinstance(value, str) else value


def compare(rows, samples):
    evaluated = []
    for row in rows:
        values = []
        for sample in samples:
            try:
                value = actual(sample, row)
                values.append(dict(status='match' if value == row['expected'] else 'different', value=value))
            except (KeyError, ValueError, TypeError) as error:
                values.append(dict(status='unverified', error=str(error)))
        # A successful mismatch is evidence of a mismatch. A pass requires both samples.
        status = ('different' if any(x['status'] == 'different' for x in values) else
                  'match' if len(values) == 2 and all(x['status'] == 'match' for x in values) else 'unverified')
        evaluated.append(dict(**row, status=status, observations=values))
    summary = {}
    for group in ('API', 'process', 'all'):
        selected = [r for r in evaluated if group == 'all' or r['group'] == group]
        count = collections.Counter(r['status'] for r in selected)
        measured = count['match'] + count['different']
        summary[group] = dict(planned=len(selected), match=count['match'], different=count['different'],
                              unverified=count['unverified'], coveragePercent=round(measured / len(selected) * 100, 2) if selected else None,
                              matchPercent=round(count['match'] / measured * 100, 2) if measured else None)
    return dict(scope='Independent own-process fixed 32-check contract; not actual Shopee collector values',
                shopeeMatchPercent=None, summary=summary, checks=evaluated)


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def score(out):
    rows = json.loads((out / 'EXPECTED-CHECKS.json').read_text(encoding='utf-8'))
    samples = [json.loads((out / ('sample-' + str(i) + '.json')).read_text(encoding='utf-8')) for i in (1, 2)]
    result = compare(rows, samples)
    write_json(out / 'RESULT.json', result)
    print(json.dumps(result['summary'], ensure_ascii=False, indent=2), flush=True)
    return result


def main(serial, ctx=None):
    if ctx is None:
        raise RuntimeError('Live measurement requires explicit authorization through the device runner.')
    out = ctx.output / ('measurement-' + dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    out.mkdir(parents=True, exist_ok=False)
    records = []
    session = dict(startedUtc=dt.datetime.now(dt.timezone.utc).isoformat(), serial=serial,
                   originalShopeeModified=False, rootUsed=False, package=PACKAGE,
                   targetSdk=35, permissions=[], inProcessShopeeTrace=False)

    def adb(name, args, timeout=20, check=True):
        r = subprocess.run([str(ctx.adb), '-s', serial] + args, capture_output=True, timeout=timeout)
        stdout, stderr = r.stdout.decode('utf-8', errors='replace'), r.stderr.decode('utf-8', errors='replace')
        (out / (name + '.txt')).write_text(stdout, encoding='utf-8')
        if stderr:
            (out / (name + '.stderr.txt')).write_text(stderr, encoding='utf-8')
        records.append(dict(name=name, args=args, exitCode=r.returncode))
        if check and r.returncode:
            raise RuntimeError(name + ': ' + stderr + stdout)
        return stdout

    installed = False
    absent_verified = False
    try:
        print(out, flush=True)
        before = adb('profile-before', ['shell', 'cat /system/Utils/PchangerExtra.properties'])
        selected = adb('identity-before', ['shell', 'cat /system/etc/PchangerIdentity.properties'])
        profile, identity = properties(before), properties(selected)
        rows = contract(profile, identity)
        write_json(out / 'EXPECTED-CHECKS.json', rows)  # Persist contract BEFORE launching any measurement.
        session['expectedChecksWrittenUtc'] = dt.datetime.now(dt.timezone.utc).isoformat()
        session['profileRevision'] = profile['revision']
        if adb('package-before', ['shell', 'pm path ' + PACKAGE], check=False).strip():
            raise RuntimeError('Own package already exists; preserve it')
        absent_verified = True
        build = json.loads(archived_input('tools/shopee-audit/work/measurement/BUILD.json').read_text(encoding='utf-8'))
        apk = pathlib.Path(build['apk'])
        if not apk.exists():
            apk = archived_input('tools/shopee-audit/work/measurement/Local-Measurement.apk')
        assert hashlib.sha256(apk.read_bytes()).hexdigest() == build['sha256']
        write_json(out / 'BUILD.json', build)
        adb('shopee-before', ['shell', 'dumpsys package com.shopee.vn'])
        adb('access', ['shell', 'id; run-as com.shopee.vn id'], check=False)
        adb('shopee-pid-before', ['shell', 'pidof com.shopee.vn'], check=False)
        session['installAttempted'] = True
        response = adb('install', ['install', '--no-incremental', str(apk)], timeout=60)
        if 'Success' not in response:
            raise RuntimeError('Install not confirmed')
        installed = True
        for index in (1, 2):
            run_id = out.name + '-' + str(index)
            adb('launch-' + str(index), ['shell', 'am start -W -n ' + PACKAGE + '/.MeasureActivity --es run ' + run_id], timeout=30)
            print('Reading sample', index, flush=True)
            sample = None
            deadline = time.monotonic() + 65
            while time.monotonic() < deadline:
                r = subprocess.run([str(ctx.adb), '-s', serial, 'shell', 'run-as', PACKAGE, 'cat', 'files/result.json'],
                                   capture_output=True, timeout=10)
                if r.returncode == 0:
                    try:
                        candidate = json.loads(r.stdout)
                        if candidate.get('run') == run_id and candidate.get('phase') == 'complete':
                            sample = candidate
                            break
                    except (ValueError, UnicodeError):
                        pass
                time.sleep(0.5)
            if sample is None:
                adb('probe-logcat', ['logcat', '-d', '-v', 'threadtime', '-t', '300', '-s', 'LocalMeasure:E', 'AndroidRuntime:E', '*:S'], check=False)
                raise RuntimeError('No complete sample within bounded wait')
            if sample.get('targetSdk') != 35 or sample.get('uid', 0) < 10000:
                raise RuntimeError('Unexpected app execution environment')
            write_json(out / ('sample-' + str(index) + '.json'), sample)
            if index == 1:
                adb('stop-own-probe', ['shell', 'am force-stop ' + PACKAGE])
        after = adb('profile-after', ['shell', 'cat /system/Utils/PchangerExtra.properties'])
        identity_after = adb('identity-after', ['shell', 'cat /system/etc/PchangerIdentity.properties'])
        session['profileUnchanged'] = before == after and selected == identity_after
        if not session['profileUnchanged']:
            raise RuntimeError('Profile changed during collection; discard aggregate score')
        score(out)
    except Exception as error:
        session['error'] = str(error)
        raise
    finally:
        if absent_verified and session.get('installAttempted'):
            # Remove only our new package, including a partial installation.
            present = adb('cleanup-check', ['shell', 'pm path ' + PACKAGE], check=False).strip()
            if present:
                adb('uninstall', ['uninstall', PACKAGE], timeout=40, check=False)
            remaining = adb('package-after', ['shell', 'pm path ' + PACKAGE], check=False).strip()
            session['cleanup'] = 'failed' if remaining else 'removed'
        adb('shopee-pid-after', ['shell', 'pidof com.shopee.vn'], check=False)
        session['endedUtc'] = dt.datetime.now(dt.timezone.utc).isoformat()
        session['commands'] = records
        write_json(out / 'SESSION.json', session)
        write_json(out / 'SHA256.json', {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file() and p.name != 'SHA256.json'})
        print('Saved:', out, flush=True)


def self_test():
    assert properties('cpu.identities=41\\:d05\\:2\\:0')['cpu.identities'] == '41:d05:2:0'
    raw = 'processor : 0\nCPU implementer : 0x41\nCPU part : 0xd05\nCPU variant : 0x2\nCPU revision : 0\n'
    assert cpu_ids(raw) == ['41:d05:2:0']
    row = dict(name='test', group='API', source='javaOsVersion', field='', expected='5.10')
    ok = {'javaOsVersion': {'status': 'observed', 'value': '5.10'}}
    bad = {'javaOsVersion': {'status': 'observed', 'value': '4.9'}}
    unknown = {'javaOsVersion': {'status': 'unverified', 'error': 'denied'}}
    assert compare([row], [ok, ok])['checks'][0]['status'] == 'match'
    assert compare([row], [ok, bad])['checks'][0]['status'] == 'different'
    assert compare([row], [ok, unknown])['checks'][0]['status'] == 'unverified'
    assert compare([row], [bad, unknown])['checks'][0]['status'] == 'different'
    assert compare([row], [unknown, unknown])['summary']['all']['matchPercent'] is None
    print('Parser, missing-data and two-sample scoring checks passed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--serial')
    parser.add_argument('--run', action='store_true')
    parser.add_argument('--allow-device-changes', action='store_true')
    parser.add_argument('--runtime-root', type=Path)
    parser.add_argument('--score-only', type=pathlib.Path)
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        self_test()
    elif args.score_only:
        score(args.score_only)
    else:
        ctx = authorize('measure-profile', args.serial, args.run, args.allow_device_changes, runtime=args.runtime_root)
        if ctx is not None:
            main(ctx.serial, ctx)
