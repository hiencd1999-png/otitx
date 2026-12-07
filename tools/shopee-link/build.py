from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from runtime_support import runtime_root, archived_input
from build_support import java_bin, build_tools, runtime_libs, dependency, source_jar
import hashlib,json,shutil,subprocess,zipfile
import xml.etree.ElementTree as ET

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
JAVA = java_bin()
TOOLS = build_tools()
WORK=HERE/'work'; DIST=HERE/'dist'
UI='com/example/fxproject/ext/DeviceWifiUi.class'
FXML='com/example/fxproject/fxml/hello-view.fxml'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def run(*args):
    result=subprocess.run([str(a) for a in args],capture_output=True,text=True,encoding='utf-8',errors='replace')
    if result.returncode: raise RuntimeError(result.stdout+result.stderr)
    if result.stdout: print(result.stdout.strip(),flush=True)

def patch_fxml(data):
    text=data.decode('utf-8')
    assert 'otisShopeeLink' not in text,'UI already patched'
    start=text.index('<Tab fx:id="mTabChange"')
    end=text.index('<graphic>',start)
    section=text[start:end]
    boundary='                     </children>\n                     <opaqueInsets>'
    panel='''                        <VBox id="otisShopeeLinkPanel" layoutX="20.0" layoutY="550.0" prefWidth="376.0" spacing="7.0">
                           <children>
                              <Label text="Link Shopee" style="-fx-text-fill: #ff785b; -fx-font-weight: bold;" />
                              <TextField id="otisShopeeLink" promptText="https://shopee.vn/..." prefHeight="32.0" />
                              <Label id="otisShopeeLinkStatus" text="Nhập link rồi bấm biểu tượng Shopee trên thẻ máy." wrapText="true" maxWidth="376.0" style="-fx-font-size: 11; -fx-text-fill: #9db0c8;" />
                           </children>
                        </VBox>
'''
    assert section.count(boundary)==1
    section=section.replace(boundary,panel+boundary)
    anchor='<AnchorPane minHeight="0.0" minWidth="0.0" prefWidth="720.0">'
    assert section.count(anchor)==1
    section=section.replace(anchor,'<ScrollPane fitToWidth="true" hbarPolicy="NEVER" style="-fx-background-color: transparent; -fx-background: #0f1a2b;"><content><AnchorPane minHeight="660.0" minWidth="0.0" prefWidth="720.0">')
    assert section.count('</AnchorPane>')==1
    section=section.replace('</AnchorPane>','</AnchorPane></content></ScrollPane>')
    text=text[:start]+section+text[end:]
    ET.fromstring(text)
    return text.encode('utf-8')

def main():
    WORK.mkdir(exist_ok=True); DIST.mkdir(exist_ok=True)
    jar=runtime_root()/'data/app/OtisTX-changer.jar'
    source=WORK/('before-'+sha(jar)+'.jar')
    if not source.exists(): shutil.copy2(jar,source)
    classes=WORK/'classes'; classes.mkdir(exist_ok=True)
    cp=';'.join(map(str,[source,runtime_libs(),TOOLS/'asm-9.7.1.jar',TOOLS/'asm-tree-9.7.1.jar']))
    run(JAVA/'javac.exe','--release','11','-encoding','UTF-8','-cp',cp,'-d',classes,*HERE.glob('*.java'))
    run(JAVA/'java.exe','-cp',str(classes)+';'+cp,'PatchShopeeLink',source,classes)
    replacement={p.relative_to(classes).as_posix():p.read_bytes() for p in classes.rglob('*.class')
                 if p.relative_to(classes).as_posix().startswith('com/example/fxproject/ext/ShopeeLink') and not p.name.startswith('ShopeeLinkTest')}
    replacement[UI]=(classes/UI).read_bytes()
    target=DIST/'OtisTX-changer-shopee-link.jar'
    with zipfile.ZipFile(source) as old,zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as new:
        replacement[FXML]=patch_fxml(old.read(FXML))
        for info in old.infolist(): new.writestr(info,replacement.pop(info.filename,old.read(info.filename)))
        for name,data in replacement.items(): new.writestr(name,data)
    with zipfile.ZipFile(source) as old,zipfile.ZipFile(target) as new:
        assert new.testzip() is None and len(new.namelist())==len(set(new.namelist()))
        changed=[n for n in old.namelist() if old.read(n)!=new.read(n)]
        assert set(changed)=={UI,FXML},changed
        added=[n for n in new.namelist() if n not in old.namelist()]
        assert added and all(n.startswith('com/example/fxproject/ext/ShopeeLink') for n in added)
    # The built artifact takes precedence over compile output, exercising the shipped hook.
    run(JAVA/'java.exe','-Xverify:all','-cp',str(target)+';'+str(classes)+';'+str(runtime_libs()),'com.example.fxproject.ext.ShopeeLinkTest',DIST/'UI-PREVIEW.png')
    report={'sourceSha256':sha(source),'jarSha256':sha(target),'changedExistingEntries':changed,
            'addedEntries':added,'tests':'ShopeeLinkTest passed','deployed':False,'singleLink':True}
    (DIST/'BUILD.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__': main()
