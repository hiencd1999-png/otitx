from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from runtime_support import runtime_root, archived_input
from build_support import java_bin, build_tools, runtime_libs, dependency, source_jar
import hashlib,json,shutil,subprocess,zipfile,sys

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
    if len(sys.argv)>1:source=Path(sys.argv[1]).resolve()
    classes=WORK/'classes';classes.mkdir(exist_ok=True)
    cp=';'.join(map(str,[source,runtime_libs(),TOOLS/'asm-9.7.1.jar',TOOLS/'asm-tree-9.7.1.jar']))
    run(JAVA/'javac.exe','--release','11','-encoding','UTF-8','-cp',cp,'-d',classes,*HERE.glob('*.java'))
    run(JAVA/'java.exe','-cp',str(classes)+';'+cp,'PatchUiTasks',source,classes)
    replacement={p.relative_to(classes).as_posix():p.read_bytes() for p in classes.rglob('*.class')
                 if p.relative_to(classes).as_posix().startswith(('com/example/fxproject/ext/UiTasks','com/example/fxproject/ext/AsyncProfiles','com/example/fxproject/ext/ExtendedUi','com/example/fxproject/ext/ShopeeAutomationUi','com/example/fxproject/ext/ShopeeLinkUi','com/package/'))
                 and not p.name.startswith('UiTasksTest')}
    target=DIST/'OtisTX-changer-ui-tasks.jar'
    with zipfile.ZipFile(source) as old,zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as new:
        assert 'com/example/fxproject/ext/UiTasks.class' not in old.namelist(),'Already patched'
        for info in old.infolist():new.writestr(info,replacement.pop(info.filename,old.read(info.filename)))
        for name,data in replacement.items():new.writestr(name,data)
    with zipfile.ZipFile(source) as old,zipfile.ZipFile(target) as new:
        assert new.testzip() is None and len(new.namelist())==len(set(new.namelist()))
        changed=[n for n in old.namelist() if old.read(n)!=new.read(n)]
        assert set(changed)=={'com/package/Oa.class','com/package/y.class','com/package/f.class','com/example/fxproject/ext/ShopeeLinkUi.class','com/example/fxproject/ext/ExtendedUi.class','com/example/fxproject/ext/ShopeeAutomationUi.class'},changed
        added=[n for n in new.namelist() if n not in old.namelist()]
        assert added and all(n.startswith(('com/example/fxproject/ext/UiTasks','com/example/fxproject/ext/AsyncProfiles','com/example/fxproject/ext/ShopeeLinkUi$')) for n in added),added
    test_cp=str(target)+';'+str(classes)+';'+str(runtime_libs())
    log=run(JAVA/'java.exe','-Xverify:all','-Dprism.order=sw','-cp',test_cp,'com.example.fxproject.ext.UiTasksTest')
    (DIST/'TASK-TEST.log').write_text(log,encoding='utf-8')
    run(JAVA/'java.exe','-Xverify:all','-Dprism.order=sw','-cp',str(target)+';'+str(archived_input('tools/shopee-link/work/classes'))+';'+str(runtime_libs()),'com.example.fxproject.ext.ShopeeLinkTest')
    result={'version':'1.1','sourceSha256':sha(app),'patchBaseSha256':sha(source),'jarSha256':sha(target),'changedExistingEntries':changed,'addedEntries':added,'deployed':False,'tests':'UiTasksTest + ShopeeLinkTest passed'}
    (DIST/'BUILD.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
