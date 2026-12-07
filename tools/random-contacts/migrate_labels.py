"""Install helper v3 and update legacy labels without regenerating contacts."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
ADB = ROOT / 'data/adb/adb.exe'
SERIAL = sys.argv[1]


def adb(*args):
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


before = snapshot()
assert 'Success' in adb('install', '-r', '-g', str(HERE / 'dist/contacts-helper.apk'))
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
(HERE / 'dist/LABEL-MIGRATION.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
