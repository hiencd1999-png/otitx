from pathlib import Path
import sys
CODE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(CODE_ROOT / 'tools'))
from device_support import context
from runtime_support import runtime_root, archived_input
"""Check full address-book replacement, Vietnamese numbers and retry idempotence."""
from pathlib import Path
import json,re,subprocess,uuid,sys

ADB = SERIAL = None


def shell(command):
 if SERIAL is None: raise RuntimeError('Authorize this device check through main first.')
 r=subprocess.run([str(ADB),'-s',SERIAL,'shell',command],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=45)
 if r.returncode:raise RuntimeError(r.stdout+r.stderr)
 return r.stdout

def state():
 out=shell('am broadcast --receiver-foreground -n com.otistx.contacts/.GenerateReceiver --es action inspect')
 m=re.search(r'OTISTX_CONTACTS_STATE owned=(\d+) total=(\d+)',out)
 assert m,out
 return tuple(map(int,m.groups()))

def generate(token):
 out=shell('am broadcast --receiver-foreground -n com.otistx.contacts/.GenerateReceiver --es action generate --es token '+token)
 m=re.search(r'OTISTX_CONTACTS_OK token='+token+r' count=(\d+)',out)
 assert m,out
 count=int(m.group(1));assert 30<=count<=50
 return count

def marked_rows():
 out=shell('content query --uri content://com.android.contacts/data --projection raw_contact_id:data2 --where "mimetype=\'vnd.android.cursor.item/vnd.otistx.synthetic-contact\' AND data1=\'otistx-local-contacts-v2\'"')
 return sorted(re.findall(r'raw_contact_id=(\d+), data2=([a-f0-9]+)',out))

def raw_ids():
 return set(map(int,re.findall(r'\b_id=(\d+)',shell('content query --uri content://com.android.contacts/raw_contacts --projection _id --where "deleted=0"'))))

def main():
    global ADB, SERIAL
    ctx = context('contacts-reset')
    if ctx is None:
        return
    ADB, SERIAL = ctx.adb, ctx.serial
    ctx.output.mkdir(parents=True, exist_ok=True)
    initial=state()
    sentinel=None
    try:
     before_ids=raw_ids()
     shell('content insert --uri content://com.android.contacts/raw_contacts --bind aggregation_mode:i:3')
     new_ids=raw_ids()-before_ids
     assert len(new_ids)==1,'Expected one new sentinel raw contact'
     sentinel=new_ids.pop()
     label='OtisTX-preserve-test-'+uuid.uuid4().hex
     shell('content insert --uri content://com.android.contacts/data --bind raw_contact_id:l:'+str(sentinel)+' --bind mimetype:s:vnd.android.cursor.item/name --bind data1:s:'+label)
     first=generate(uuid.uuid4().hex)
     one=marked_rows()
     token=uuid.uuid4().hex
     second=generate(token)
     two=marked_rows()
     assert len(one)==first and len(two)==second
     assert set(i for i,t in one).isdisjoint(i for i,t in two),'Previous batch must be replaced'
     assert generate(token)==second and marked_rows()==two,'Retry must retain identical raw contact IDs'
     assert state()==(second,second)
     saved=shell('content query --uri content://com.android.contacts/data --projection data1 --where "raw_contact_id='+str(sentinel)+'"')
     assert 'No result found.' in saved,'Old unmarked contact must also be deleted'
     numbers=shell('content query --uri content://com.android.contacts/data --projection data1 --where "mimetype=\'vnd.android.cursor.item/phone_v2\' AND data2=2 AND data3 IS NULL"')
     phones=re.findall(r'data1=(\d+)',numbers)
     assert len(phones)==second and len(set(phones))==second
     prefixes={'032','033','034','035','036','037','038','039','086','096','097','098','070','076','077','078','079','089','090','093','081','082','083','084','085','088','091','094'}
     assert all(re.fullmatch(r'0\d{9}',n) and n[:3] in prefixes for n in phones)
     result={'passed':True,'firstBatchCount':first,'finalBatchCount':second,'oldBatchReplaced':True,'retryIdsUnchanged':True,'unmarkedOldContactDeleted':True,'uniqueSyntheticPhoneNumbers':True,'vietnamMobileFormatVerified':True}
    finally:
     if sentinel is not None:
      shell('content delete --uri content://com.android.contacts/raw_contacts/'+str(sentinel))
    result['finalOwnedAndTotal']=state()
    (ctx.output / 'DEVICE-TESTS.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()
