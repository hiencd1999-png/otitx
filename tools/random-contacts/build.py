from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from runtime_support import runtime_root, archived_input
from build_support import java_bin, build_tools, runtime_libs, dependency, source_jar
import hashlib,json,shutil,subprocess,zipfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
TOOLS = build_tools()
JAVA = java_bin()
WORK=HERE/'work';DIST=HERE/'dist'
WORK.mkdir(exist_ok=True);DIST.mkdir(exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def run(*args):
 r=subprocess.run([str(x) for x in args],capture_output=True,text=True,encoding='utf-8',errors='replace')
 if r.returncode:raise RuntimeError(r.stdout+r.stderr)
 if r.stdout:print(r.stdout.strip(),flush=True)

def main():
 current=runtime_root()/'data/app/OtisTX-changer.jar'
 source=WORK/('before-'+sha(current)+'.jar')
 if not source.exists():shutil.copy2(current,source)
 with zipfile.ZipFile(source) as z:
  helper_only='com/example/fxproject/ext/contacts-helper.apk' in z.namelist()
 android=TOOLS/'android-4.1.1.4.jar'
 device=WORK/'device-classes';device.mkdir(exist_ok=True)
 dex=WORK/'device-dex';dex.mkdir(exist_ok=True)
 run(JAVA/'javac.exe','--release','8','-encoding','UTF-8','-cp',android,'-d',device,HERE/'ContactsRuntime.java',HERE/'GenerateReceiver.java')
 run(JAVA/'java.exe','-cp',TOOLS/'r8-8.3.37.jar','com.android.tools.r8.D8','--min-api','26','--no-desugaring','--output',dex,*device.rglob('*.class'))
 sdk=next((TOOLS/'android-build-tools-34').rglob('aapt.exe')).parent
 unsigned=WORK/'helper-unsigned.apk'
 run(sdk/'aapt.exe','package','-f','-M',HERE/'AndroidManifest.xml','-I',android,'-F',unsigned)
 with zipfile.ZipFile(unsigned,'a',zipfile.ZIP_DEFLATED) as z:z.write(dex/'classes.dex','classes.dex')
 aligned=WORK/'helper-aligned.apk'
 run(sdk/'zipalign.exe','-f','4',unsigned,aligned)
 key=runtime_root()/'private/keys/contacts-local.p12'
 key.parent.mkdir(parents=True,exist_ok=True)
 if not key.exists():run(JAVA/'keytool.exe','-genkeypair','-keystore',key,'-storetype','PKCS12','-storepass','android','-keypass','android','-alias','contacts','-keyalg','RSA','-keysize','2048','-validity','3650','-dname','CN=OtisTX Local Synthetic Contacts')
 runtime=DIST/'contacts-helper.apk'
 run(JAVA/'java.exe','-jar',sdk/'lib/apksigner.jar','sign','--ks',key,'--ks-pass','pass:android','--out',runtime,aligned)
 run(JAVA/'java.exe','-jar',sdk/'lib/apksigner.jar','verify','--verbose',runtime)
 classes=WORK/'pc-classes';classes.mkdir(exist_ok=True)
 cp=';'.join(map(str,[source,runtime_libs(),TOOLS/'asm-9.7.1.jar',TOOLS/'asm-tree-9.7.1.jar']))
 replacements={}
 if not helper_only:
  run(JAVA/'javac.exe','--release','11','-encoding','UTF-8','-cp',cp,'-d',classes,HERE/'SyntheticContacts.java',HERE/'PatchContacts.java')
  run(JAVA/'java.exe','-cp',str(classes)+';'+cp,'PatchContacts',source,classes)
  replacements={p.relative_to(classes).as_posix():p.read_bytes() for p in classes.rglob('*.class') if p.relative_to(classes).as_posix().startswith('com/example/fxproject/ext/')}
 replacements['com/example/fxproject/ext/contacts-helper.apk']=runtime.read_bytes()
 target=DIST/'OtisTX-changer-contacts.jar'
 with zipfile.ZipFile(source) as old,zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as new:
  for info in old.infolist():new.writestr(info,replacements.pop(info.filename,old.read(info.filename)))
  for name,data in replacements.items():new.writestr(name,data)
 with zipfile.ZipFile(source) as old,zipfile.ZipFile(target) as new:
  assert new.testzip() is None and len(new.namelist())==len(set(new.namelist()))
  changed=[n for n in old.namelist() if old.read(n)!=new.read(n)]
  expected={'com/example/fxproject/ext/contacts-helper.apk'} if helper_only else {'com/example/fxproject/ext/RecoveryTransaction.class','com/example/fxproject/ext/AutoChange.class'}
  assert set(changed)==expected,changed
  assert old.read('com/package/J.class')==new.read('com/package/J.class'),'Preserve View fix'
  assert old.read('pchanger-extra/apply-profile.sh')==new.read('pchanger-extra/apply-profile.sh'),'Preserve Change compatibility fix'
 report={'sourceSha256':sha(source),'patchBaseSha256':sha(source),'jarSha256':sha(target),'runtimeSha256':sha(runtime),'changedExistingEntries':changed,'deployed':False,'contactsRange':[30,50],'numberFormat':'Vietnam mobile, 10 digits','phoneType':'mobile','customPhoneLabel':None,'clearsAllContacts':True,'preservesUnmarkedContacts':False,'helperVersion':3}
 (DIST/'BUILD.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps(report,indent=2))

if __name__=='__main__':main()
