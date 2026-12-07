from pathlib import Path
import sys
CODE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(CODE_ROOT / 'tools'))
from device_support import context
from runtime_support import runtime_root, archived_input
"""Install helper v3 and update legacy labels without regenerating contacts."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import re
import subprocess
import sys

ADB = SERIAL = None


def adb(*args):
    if SERIAL is None: raise RuntimeError('Authorize this device check through main first.')
    result = subprocess.run([str(ADB), '-s', SERIAL, *args], capture_output=True,
                            text=True, encoding='utf-8', errors='strict', timeout=90)
    if result.returncode:
        raise RuntimeError(result.stderr)
    return result.stdout


def shell(command):
    return adb('shell', command)


def query(uri, projection, where=None):
    command = 'content query --uri content://com.android.contacts/' + uri + ' --projection ' + projection
    if where:
        command += ' --where "' + where + '"'
    result = shell(command)
    if 'Error' in result or 'Exception' in result:
        raise RuntimeError('Contacts query failed')
    return sorted(re.sub(r'^Row: \d+ ', '', line) for line in result.splitlines())


def snapshot():
    return {
        'raw': query('raw_contacts', '_id:account_name:account_type', 'deleted=0'),
        'names': query('data', '_id:raw_contact_id:data1', "mimetype='vnd.android.cursor.item/name'"),
        'phones': query('data', '_id:raw_contact_id:data1', "mimetype='vnd.android.cursor.item/phone_v2'"),
        'ownership': query('data', '_id:raw_contact_id:data1:data2',
                           "mimetype='vnd.android.cursor.item/vnd.otistx.synthetic-contact'"),
    }


def normalize():
    result = shell('am broadcast --receiver-foreground -n com.otistx.contacts/.GenerateReceiver --es action normalize-labels')
    match = re.search(r'OTISTX_CONTACTS_LABELS_OK updated=(\d+)', result)
    if not match:
        raise RuntimeError('Helper did not confirm label migration')
    return int(match.group(1))


def main():
    global ADB, SERIAL
    ctx = context('contacts-labels')
    if ctx is None:
        return
    ADB, SERIAL = ctx.adb, ctx.serial
    ctx.output.mkdir(parents=True, exist_ok=True)
    before = snapshot()
    assert 'Success' in adb('install', '-r', '-g', str(archived_input('tools/random-contacts/dist/contacts-helper.apk')))
    changed = normalize()
    assert snapshot() == before, 'Contact identity/number changed during migration'
    assert normalize() == 0, 'Label migration must be idempotent'
    assert snapshot() == before
    owned = set(re.findall(r'raw_contact_id=(\d+)', '\n'.join(before['ownership'])))
    types = query('data', 'raw_contact_id:data2:data3', "mimetype='vnd.android.cursor.item/phone_v2'")
    verified = 0
    for row in types:
        match = re.search(r'raw_contact_id=(\d+), data2=(\d+), data3=(.*)', row)
        if match and match.group(1) in owned:
            assert match.group(2) == '2' and match.group(3) == 'NULL', 'Owned phone label was not normalized'
            verified += 1
    assert verified == len(owned) and verified > 0
    result = {'passed': True, 'helperVersion': 3, 'labelsUpdated': changed,
              'mobilePhoneRowsVerified': verified, 'namesNumbersAndIdsUnchanged': True,
              'ownershipMarkersUnchanged': True, 'retryUpdated': 0,
              'snapshotSha256': hashlib.sha256(json.dumps(before, sort_keys=True).encode()).hexdigest(),
              'fullChangeRunDuringTest': False, 'verifiedUtc': datetime.now(timezone.utc).isoformat()}
    (ctx.output / 'LABEL-MIGRATION.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
