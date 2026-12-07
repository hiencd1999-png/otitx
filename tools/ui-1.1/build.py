from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from runtime_support import runtime_root, archived_input
from build_support import java_bin, build_tools, runtime_libs, dependency, source_jar
import hashlib,json,shutil,subprocess,zipfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
JAVA = java_bin()
TOOLS = build_tools()
WORK=HERE/'work';DIST=HERE/'dist'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def run(*args):
    result=subprocess.run([str(a) for a in args],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=90)
    if result.returncode:raise RuntimeError(result.stdout+result.stderr)
    if result.stdout:print(result.stdout.strip(),flush=True)
    return result.stdout+result.stderr

def main():
    WORK.mkdir(exist_ok=True);DIST.mkdir(exist_ok=True)
    app=runtime_root()/'data/app/OtisTX-changer.jar'
    source=WORK/('before-'+sha(app)+'.jar')
    if not source.exists():shutil.copy2(app,source)
    classes=WORK/'classes';classes.mkdir(exist_ok=True)
    cp=';'.join(map(str,[source,runtime_libs(),TOOLS/'asm-9.7.1.jar',TOOLS/'asm-tree-9.7.1.jar']))
    run(JAVA/'javac.exe','--release','11','-encoding','UTF-8','-cp',cp,'-d',classes,*HERE.glob('*.java'))
    run(JAVA/'java.exe','-cp',str(classes)+';'+cp,'PatchRendering',source,classes)
    replacements={p.relative_to(classes).as_posix():p.read_bytes() for p in classes.rglob('*.class')
                  if p.relative_to(classes).as_posix().startswith('com/example/fxproject/')}
    manifest='META-INF/MANIFEST.MF'
    css='com/example/fxproject/ext/otistx-orbit.css'
    target=DIST/'OtisTX-changer-1.1.jar'
    with zipfile.ZipFile(source) as old,zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as new:
        text=old.read(manifest).decode().replace('\r','').rstrip('\n')
        assert 'Implementation-Version:' not in text
        replacements[manifest]=(text+'\nImplementation-Version: 1.1\n\n').replace('\n','\r\n').encode()
        replacements[css]=old.read(css)+b'\n'+(HERE/'rendering.css').read_bytes()
        for info in old.infolist():new.writestr(info,replacements.pop(info.filename,old.read(info.filename)))
        for name,data in replacements.items():new.writestr(name,data)
    with zipfile.ZipFile(source) as old,zipfile.ZipFile(target) as new:
        assert new.testzip() is None and len(new.namelist())==len(set(new.namelist()))
        changed=[n for n in old.namelist() if old.read(n)!=new.read(n)]
        assert set(changed)=={manifest,css,'com/example/fxproject/HelloApplication.class','com/example/fxproject/ext/OriginalLauncher.class','com/example/fxproject/ext/DesktopIdentity.class','com/example/fxproject/ext/ShopeeLinkUi.class'},changed
        added=[n for n in new.namelist() if n not in old.namelist()]
        assert added==['com/example/fxproject/ext/UiRendering.class'],added
    test_cp=str(target)+';'+str(classes)+';'+str(runtime_libs())
    log=run(JAVA/'java.exe','-Xverify:all','-Dprism.order=sw','-Dprism.verbose=true','-cp',test_cp,'RenderingTest',target,DIST/'UI-1.1.png')
    assert 'com.sun.prism.sw.SWPipeline' in log,'Software pipeline was not initialized'
    (DIST/'RENDERING-TEST.log').write_text(log,encoding='utf-8')
    run(JAVA/'java.exe','-Xverify:all','-Dprism.order=sw','-cp',str(target)+';'+str(archived_input('tools/shopee-link/work/classes'))+';'+str(runtime_libs()),'com.example.fxproject.ext.ShopeeLinkTest')
    result={'version':'1.1','sourceSha256':sha(source),'jarSha256':sha(target),'changedExistingEntries':changed,'addedEntries':added,'renderer':'sw','mainStageStyle':'UNDECORATED','mainRootCache':False,'deployed':False,'tests':'RenderingTest + ShopeeLinkTest passed'}
    (DIST/'BUILD.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
