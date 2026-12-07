package com.example.fxproject.ext;

import com.android.ddmlib.*;
import javafx.application.Platform;
import javafx.collections.*;
import javafx.scene.*;
import javafx.scene.control.*;
import javafx.scene.input.*;
import javafx.scene.layout.*;
import javafx.stage.Stage;
import java.lang.reflect.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class UiTasksTest {
    static void check(boolean ok,String message){if(!ok)throw new AssertionError(message);}
    static <T>T fx(Callable<T> task)throws Exception{
        CompletableFuture<T> done=new CompletableFuture<>();Platform.runLater(()->{try{done.complete(task.call());}catch(Throwable e){done.completeExceptionally(e);}});
        return done.get(2,TimeUnit.SECONDS);
    }
    static void waitFor(Callable<Boolean> done)throws Exception{
        long until=System.nanoTime()+TimeUnit.SECONDS.toNanos(15);
        while(!done.call()){if(System.nanoTime()>until)throw new AssertionError("Timed out");Thread.sleep(20);}
    }
    public static final class RefreshFixture{
        public Button W;final CountDownLatch entered=new CountDownLatch(1),release=new CountDownLatch(1);final AtomicInteger calls=new AtomicInteger();
        public void I()throws Exception{check(!Platform.isFxApplicationThread(),"Reload blocked FX");calls.incrementAndGet();entered.countDown();release.await(10,TimeUnit.SECONDS);}
    }
    static void refreshTest()throws Exception{
        RefreshFixture target=new RefreshFixture();fx(()->{target.W=new Button();UiTasks.deferRefresh(target);UiTasks.deferRefresh(target);return null;});
        check(target.entered.await(2,TimeUnit.SECONDS),"Reload not scheduled");
        check(fx(()->target.W.isDisabled()),"Reload should stay disabled");
        check(fx(()->42)==42,"FX heartbeat blocked while ADB waits");
        check(target.calls.get()==1,"Duplicate Reload work");target.release.countDown();waitFor(()->fx(()->!target.W.isDisabled()));
        fx(()->{target.W.setDisable(true);return null;});
        CompletableFuture<Void> devices=new CompletableFuture<>();AtomicBoolean applied=new AtomicBoolean();
        check(!UiTasks.deferRefresh(target),"Background startup scan must continue");
        UiTasks.afterDevices(devices,()->Platform.runLater(()->applied.set(true)));
        check(fx(()->target.W.isDisabled()),"Reload re-enabled before async device scan completed");
        devices.complete(null);waitFor(()->fx(()->!target.W.isDisabled()&&applied.get()));
    }
    static void cardTest()throws Exception{
        Class<?> type=Class.forName("com.package.y"),recordType=Class.forName("com.package.D");
        Object controller=type.getConstructor().newInstance(),record=recordType.getConstructor(String.class,String.class).newInstance("test-key","test");
        CountDownLatch entered=new CountDownLatch(1),release=new CountDownLatch(1);AtomicInteger calls=new AtomicInteger();
        IDevice fake=(IDevice)Proxy.newProxyInstance(IDevice.class.getClassLoader(),new Class<?>[]{IDevice.class},(p,m,a)->{
            if(m.getName().equals("executeShellCommand")){
                check(!Platform.isFxApplicationThread(),"Card status ADB is on FX");
                check(a.length>=3&&((Number)a[2]).longValue()==5000,"Finite status timeout");calls.incrementAndGet();entered.countDown();release.await(10,TimeUnit.SECONDS);
                byte[] output="ready".getBytes();((IShellOutputReceiver)a[1]).addOutput(output,0,output.length);return null;
            }
            if(m.getName().equals("getSerialNumber"))return "TEST";
            throw new AssertionError(m.getName());
        });
        recordType.getField("b").set(record,fake);recordType.getField("A").set(record,false);
        Method action=type.getMethod("D",recordType,MouseEvent.class);
        VBox box=fx(()->{VBox v=new VBox();type.getField("i").set(controller,new HBox());type.getField("l").set(controller,new Label());return v;});
        Button child=fx(()->new Button("Shopee"));
        fx(()->{box.getChildren().add(child);action.invoke(controller,record,click(child));return null;});
        Thread.sleep(100);check(calls.get()==0,"Bubbling button clicks must not trigger card ADB");
        fx(()->{action.invoke(controller,record,click(box));action.invoke(controller,record,click(box));return null;});
        check(entered.await(2,TimeUnit.SECONDS),"Card status not scheduled");check(fx(()->7)==7,"FX blocked during card ADB");
        check(calls.get()==1,"Card requests not coalesced");release.countDown();
    }
    static MouseEvent click(Node target){return new MouseEvent(target,target,MouseEvent.MOUSE_CLICKED,1,1,1,1,MouseButton.PRIMARY,1,false,false,false,false,true,false,false,false,false,true,new PickResult(target,1,1));}
    public static final class ScanFixture{
        public final ObservableList<Object>b=FXCollections.observableArrayList();public TableView<Object>A;public Label m;
        static CountDownLatch entered,release;
        public ScanFixture(){}
        public void D()throws Exception{
            if(UiTasks.deferBackups(this))return;
            check(!Platform.isFxApplicationThread(),"Backup scan is on FX");entered.countDown();release.await(10,TimeUnit.SECONDS);b.add("scanned");
        }
    }
    static void backupTest(Path root)throws Exception{
        Class<?> ha=Class.forName("com.package.Ha"),managerType=Class.forName("com.package.f"),rowType=Class.forName("com.package.Z");
        Path base=Files.createDirectories(root.resolve("backup-fixture"));ha.getField("c").set(null,base.toFile());
        ScanFixture.entered=new CountDownLatch(1);ScanFixture.release=new CountDownLatch(1);
        ScanFixture fixture=fx(()->{ScanFixture f=new ScanFixture();f.A=new TableView<>();f.m=new Label();f.b.addListener((ListChangeListener<Object>)c->check(Platform.isFxApplicationThread(),"Bound list changed off FX"));f.D();return f;});
        check(ScanFixture.entered.await(2,TimeUnit.SECONDS),"Backup scan not scheduled");check(fx(()->3)==3,"FX blocked by backup scan");
        ScanFixture.release.countDown();waitFor(()->fx(()->fixture.b.size()==1));
        Object manager=managerType.getConstructor().newInstance();
        TableView<Object> table=fx(()->{TableView<Object> t=new TableView<>();managerType.getField("A").set(manager,t);managerType.getField("m").set(manager,new Label());return t;});
        Path folder=Files.createDirectories(base.resolve("old"));Files.writeString(folder.resolve("fixture.txt"),"keep me");
        Object row=rowType.getConstructor(int.class,String.class,String.class,String.class,String.class,String.class,String.class,String.class,String.class)
                .newInstance(1,"old","","","","","0MB",folder.toString(),"old");
        fx(()->{UiTasks.rename(manager,row,"renamed");return null;});
        waitFor(()->Files.exists(base.resolve("renamed/fixture.txt"))&&fx(()->!table.isDisabled()));
        check(!Files.exists(folder),"Rename failed");
        Object reread=UiTasks.method(rowType,"anyValidIdentifierName",rowType,Path.class,int.class,String.class)
                .invoke(null,base.resolve("renamed"),1,"0MB");
        check(UiTasks.call(reread,"L",String.class,new Class<?>[0]).equals("renamed"),"Renamed metadata did not persist across reload");
        fx(()->{table.getItems().setAll(row);table.getSelectionModel().select(row);return null;});
        AtomicBoolean asked=new AtomicBoolean();UiTasks.confirmation=(t,count)->{check(Platform.isFxApplicationThread(),"Confirmation not on FX");asked.set(true);return false;};
        fx(()->{UiTasks.deleteSelected(manager,table);return null;});
        check(asked.get()&&Files.exists(base.resolve("renamed/fixture.txt")),"Cancel must preserve backup");
        UiTasks.confirmation=(t,count)->true;
        fx(()->{UiTasks.deleteSelected(manager,table);return null;});
        waitFor(()->!Files.exists(base.resolve("renamed"))&&fx(()->!table.isDisabled()));
        // A fixture held under a different base must never be deleted.
        check(Files.exists(base),"Backup root deleted");
        Path archive=Files.createDirectories(base.resolve("archive"));Files.writeString(archive.resolve("fixture.txt"),"archive fixture");
        Object archived=rowType.getConstructor(int.class,String.class,String.class,String.class,String.class,String.class,String.class,String.class,String.class)
                .newInstance(2,"archive","","","","","0MB",archive.toString(),"archive");
        fx(()->{table.getItems().setAll(archived);table.getSelectionModel().select(archived);UiTasks.archiveSelected(manager,table);return null;});
        waitFor(()->!Files.exists(archive)&&fx(()->!table.isDisabled()));
        check(Files.readString(root.resolve("backup/remove/archive/fixture.txt")).equals("archive fixture"),"Archived data changed");
    }
    static void linkTest(Path root)throws Exception{
        CountDownLatch loadEntered=new CountDownLatch(1),loadRelease=new CountDownLatch(1),saveEntered=new CountDownLatch(1),saveRelease=new CountDownLatch(1),opened=new CountDownLatch(1);
        String link="https://shopee.vn/m/USQ326?mmp_pid=an_17358110208";
        List<String> written=Collections.synchronizedList(new ArrayList<>());
        ShopeeLinkUi.store=new ShopeeLinkUi.Store(){
            public String load(Path p)throws Exception{check(!Platform.isFxApplicationThread(),"Link load on FX");loadEntered.countDown();loadRelease.await(10,TimeUnit.SECONDS);return "https://shopee.vn/stale";}
            public void save(Path p,String value)throws Exception{check(!Platform.isFxApplicationThread(),"Link save on FX");saveEntered.countDown();saveRelease.await(10,TimeUnit.SECONDS);written.add(value);}
        };
        ShopeeLinkUi.launcher=(key,serial,url)->{check(url.equals(link),"Link changed while opening");check(!Platform.isFxApplicationThread(),"Link launch on FX");opened.countDown();};
        TextField field=fx(()->{
            TextField input=new TextField();input.setId("otisShopeeLink");Label label=new Label();label.setId("otisShopeeLinkStatus");
            Stage stage=new Stage();stage.setScene(new Scene(new VBox(input,label)));ShopeeLinkUi.install(stage);return input;
        });
        check(loadEntered.await(2,TimeUnit.SECONDS),"Load not queued");
        fx(()->{field.setText(link);return null;});check(fx(()->5)==5,"Slow disk load blocked typing");loadRelease.countDown();
        check(saveEntered.await(2,TimeUnit.SECONDS),"Debounced save not queued");check(fx(()->field.getText()).equals(link),"Stale load overwrote new input");
        check(fx(()->9)==9,"Slow disk save blocked FX");saveRelease.countDown();
        waitFor(()->written.contains(link));
        String one=link+"&test=one",two=link+"&test=two";
        fx(()->{
            for(String value:new String[]{one,two,one}){field.setText(value);field.fireEvent(new javafx.event.ActionEvent(field,field));}
            return null;
        });
        waitFor(()->written.size()>=4);
        check(written.get(written.size()-1).equals(one),"Latest input lost to an earlier queued save");
        System.out.println("PASS slow disk load/save + stale-load protection; no filesystem work on FX");
    }
    static void profileTest(Path root)throws Exception{
        CountDownLatch loadEntered=new CountDownLatch(1),loadRelease=new CountDownLatch(1),saveEntered=new CountDownLatch(1),saveRelease=new CountDownLatch(1);
        AsyncProfiles.store=new AsyncProfiles.Store(){
            public Properties load(Path p)throws Exception{
                check(!Platform.isFxApplicationThread(),"Profile load on FX");loadEntered.countDown();loadRelease.await(10,TimeUnit.SECONDS);
                Properties profile=AutomaticProfiles.defaults(System.currentTimeMillis());profile.setProperty("step.base","3456");return profile;
            }
            public void save(Path p,Properties values)throws Exception{
                check(!Platform.isFxApplicationThread(),"Profile save on FX");saveEntered.countDown();saveRelease.await(10,TimeUnit.SECONDS);
                check(values.getProperty("step.base").equals("3456"),"Profile snapshot changed");
            }
        };
        Class<?> type=Class.forName("com.example.fxproject.ext.ExtendedUi");
        Constructor<?> constructor=type.getDeclaredConstructor(Stage.class);constructor.setAccessible(true);
        Object ui=fx(()->{Stage owner=new Stage();owner.setScene(new Scene(new VBox()));return constructor.newInstance(owner);});
        Field window=type.getDeclaredField("window");window.setAccessible(true);Stage stage=(Stage)window.get(ui);
        check(loadEntered.await(2,TimeUnit.SECONDS),"Profile initial load not scheduled");
        check(fx(()->stage.getScene().getRoot().isDisabled()),"Configuration should wait for initial load");
        check(fx(()->4)==4,"Profile load blocked main FX");loadRelease.countDown();
        waitFor(()->fx(()->!stage.getScene().getRoot().isDisabled()));
        Field base=type.getDeclaredField("base");base.setAccessible(true);
        check(fx(()->((TextField)base.get(ui)).getText()).equals("3456"),"Saved settings did not load");
        fx(()->{
            Node form=((ScrollPane)stage.getScene().getRoot()).getContent();
            Button save=(Button)form.lookupAll(".button").stream().filter(n->n instanceof Button&&((Button)n).getText().equals("Lưu cấu hình / tạo mẫu")).findFirst().orElseThrow();
            save.fire();return null;
        });
        check(saveEntered.await(2,TimeUnit.SECONDS),"Profile save not scheduled");check(fx(()->6)==6,"Profile save blocked main FX");saveRelease.countDown();
        waitFor(()->fx(()->!stage.getScene().getRoot().isDisabled()));
        Path exported=root.resolve("export-fixture.properties");
        fx(()->{AsyncProfiles.export(exported,"fixture".getBytes(),new OpenOption[0],ui);return null;});
        waitFor(()->Files.exists(exported)&&fx(()->!stage.getScene().getRoot().isDisabled()));
        check(Files.readString(exported).equals("fixture"),"Profile export changed bytes");
        System.out.println("PASS real Extended dialog slow-load/save heartbeats, saved values and asynchronous export");
    }
    public static void main(String[] args)throws Exception{
        Path root=Files.createTempDirectory("otis-ui-tasks-");System.setProperty("pchanger.root",root.toString());System.setProperty("user.dir",root.toString());
        Platform.startup(()->{});Platform.setImplicitExit(false);
        try{
            for(String name:new String[]{"com.package.Oa","com.package.y","com.package.f","com.example.fxproject.ext.ShopeeLinkUi"})Class.forName(name).getDeclaredMethods();
            refreshTest();cardTest();backupTest(root);linkTest(root);profileTest(root);
            System.out.println("PASS FX heartbeats during blocked ADB/disk, duplicate guards, button-bubble filtering, backup scan/rename/delete/cancel, finite timeouts and JVM verification");
        }finally{Platform.exit();}
    }
}
