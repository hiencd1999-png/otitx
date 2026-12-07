package com.example.fxproject.ext;

import com.android.ddmlib.*;
import javafx.application.Platform;
import javafx.collections.ObservableList;
import javafx.event.EventTarget;
import javafx.scene.Node;
import javafx.scene.control.*;
import javafx.scene.input.MouseEvent;
import javafx.scene.layout.HBox;
import java.io.*;
import java.lang.reflect.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

/** Preserve the existing workflows while keeping waits and filesystem work off FX. */
public final class UiTasks {
    static final ExecutorService IO=Executors.newFixedThreadPool(4,r->daemon(r,"otis-ui-io"));
    static final ExecutorService BACKUPS=Executors.newSingleThreadExecutor(r->daemon(r,"otis-backup-io"));
    private static final Map<Object,AtomicBoolean> refreshes=new ConcurrentHashMap<>();
    private static final Map<Object,Scan> scans=new ConcurrentHashMap<>();
    private static final Map<Object,AtomicBoolean> inspections=Collections.synchronizedMap(new WeakHashMap<>());
    private static final ThreadLocal<Boolean> rawScan=ThreadLocal.withInitial(()->false);
    private static final ThreadLocal<Boolean> refreshContinuation=ThreadLocal.withInitial(()->false);
    private static final ThreadLocal<Map<IDevice,String>> sortCache=new ThreadLocal<>();
    private static final ThreadLocal<Object> refreshOwner=new ThreadLocal<>();
    interface Confirmation { boolean approve(TableView<?> table,int count); }
    static Confirmation confirmation=(table,count)->{
        Alert ask=new Alert(Alert.AlertType.CONFIRMATION,"Xoá vĩnh viễn "+count+" mục?",ButtonType.OK,ButtonType.CANCEL);
        ask.setHeaderText(null);BackupDialogOwner.prepare(ask,table);
        return ask.showAndWait().orElse(ButtonType.CANCEL)==ButtonType.OK;
    };
    private static Thread daemon(Runnable r,String name){Thread t=new Thread(r,name);t.setDaemon(true);return t;}
    static Object field(Object target,String name)throws Exception{return target.getClass().getField(name).get(target);}
    static Method method(Class<?> owner,String name,Class<?> result,Class<?>...params)throws Exception {
        for(Method m:owner.getMethods())if(m.getName().equals(name)&&m.getReturnType()==result&&Arrays.equals(m.getParameterTypes(),params))return m;
        throw new NoSuchMethodException(owner.getName()+"."+name+Arrays.toString(params));
    }
    static Object call(Object target,String name,Class<?> result,Class<?>[] types,Object...args)throws Exception {
        try{return method(target.getClass(),name,result,types).invoke(target,args);}
        catch(InvocationTargetException error){Throwable cause=error.getCause();if(cause instanceof Exception)throw (Exception)cause;throw error;}
    }
    static void fx(Runnable task){if(Platform.isFxApplicationThread())task.run();else Platform.runLater(task);}
    static void error(Object owner,Throwable failure){
        failure.printStackTrace();fx(()->{
            Alert alert=new Alert(Alert.AlertType.ERROR,"Không hoàn tất tác vụ: "+failure.getMessage(),ButtonType.OK);
            alert.setHeaderText("OtisTX changer");
            if(owner instanceof TableView)BackupDialogOwner.prepare(alert,(TableView<?>)owner);
            alert.show();
        });
    }
    public static void installMain(Object controller){
        try {
            Button reload=(Button)field(controller,"W");
            reload.setOnAction(event->{try{
                List<?> devices=(List<?>)field(controller,"q");
                if(devices!=null)for(Object entry:devices)if(Boolean.TRUE.equals(field(field(entry,"A"),"A")))
                    throw new IllegalStateException("Chờ tác vụ thiết bị kết thúc trước khi Reload.");
                call(controller,"I",void.class,new Class<?>[0]);
                Object backups=controller.getClass().getField("R").get(null);
                if(backups!=null)call(backups,"D",void.class,new Class<?>[0]);
            }catch(Exception failure){error(null,failure);}});
        }catch(Exception failure){throw new IllegalStateException("Không nối được Reload nền",failure);}
    }
    public static boolean deferRefresh(Object controller){
        if(!Platform.isFxApplicationThread()){refreshOwner.set(controller);return false;}
        AtomicBoolean busy=refreshes.computeIfAbsent(controller,k->new AtomicBoolean());
        if(!busy.compareAndSet(false,true))return true;
        try{((Button)field(controller,"W")).setDisable(true);}catch(Exception failure){error(null,failure);}
        IO.execute(()->{
            refreshContinuation.set(false);
            sortCache.set(new IdentityHashMap<>());
            try{call(controller,"I",void.class,new Class<?>[0]);}
            catch(Exception failure){error(null,failure);}
            finally{if(!refreshContinuation.get())finishRefresh(controller);refreshContinuation.remove();sortCache.remove();refreshOwner.remove();}
        });return true;
    }
    public static CompletableFuture<?> afterDevices(CompletableFuture<?> future,Runnable apply){
        Object controller=Objects.requireNonNull(refreshOwner.get(),"Missing Reload owner");
        refreshOwner.remove();
        refreshContinuation.set(true);
        return future.handle((ignored,failure)->{
            try{if(failure!=null)error(null,failure);else apply.run();}
            catch(Throwable error){error(null,error);}
            finally{Platform.runLater(()->finishRefresh(controller));}
            return null;
        });
    }
    private static void finishRefresh(Object controller){fx(()->{
        refreshes.computeIfAbsent(controller,k->new AtomicBoolean()).set(false);
        try{((Button)field(controller,"W")).setDisable(false);}catch(Exception failure){error(null,failure);}
    });}
    public static boolean deferCard(Object controller,Object record,MouseEvent event){
        if(!Platform.isFxApplicationThread())return false;
        try {
            EventTarget target=event.getTarget();
            for(Node node=target instanceof Node?(Node)target:null;node!=null;node=node.getParent())
                if(node instanceof ButtonBase||node instanceof TextInputControl)return true;
            if(((HBox)field(controller,"i")).isDisabled()||Boolean.TRUE.equals(field(record,"A")))return true;
            AtomicBoolean busy=inspections.computeIfAbsent(controller,k->new AtomicBoolean());
            if(busy.compareAndSet(false,true))IO.execute(()->{
                try{call(controller,"D",void.class,new Class<?>[]{record.getClass(),MouseEvent.class},record,event);}
                catch(Exception failure){status(controller,"Không đọc được máy: "+failure.getMessage());}
                finally{busy.set(false);}
            });
        }catch(Exception failure){status(controller,failure.getMessage());}
        return true;
    }
    public static boolean disabled(HBox node){return Platform.isFxApplicationThread()&&node.isDisabled();}
    public static String shell(IDevice device,String command)throws Exception {
        if(Platform.isFxApplicationThread())throw new IllegalStateException("ADB cannot run on FX");
        CollectingOutputReceiver receiver=new CollectingOutputReceiver();
        device.executeShellCommand(command,receiver,5000);return receiver.getOutput().trim();
    }
    public static String sortIdentity(IDevice device,String command)throws Exception {
        Map<IDevice,String> cache=sortCache.get();
        if(cache!=null&&cache.containsKey(device))return cache.get(device);
        String value=shell(device,command);if(cache!=null)cache.put(device,value);return value;
    }
    private static void status(Object controller,String text){fx(()->{try{
        call(controller,"anyValidIdentifierName",void.class,new Class<?>[]{boolean.class,String.class},true,text);
    }catch(Exception failure){failure.printStackTrace();}});}
    public static String queuedShell(IDevice device,String command,Object controller){
        IO.execute(()->{try{shell(device,command);status(controller,"Đã mở link trên máy.");}
            catch(Exception failure){status(controller,"Không mở được link: "+failure.getMessage());}});
        return "";
    }
    public static String queuedShell(IDevice device,String command){
        IO.execute(()->{try{shell(device,command);}catch(Exception failure){error(null,failure);}});return "";
    }
    public static void consumeAndClose(java.util.stream.Stream<?> stream,java.util.function.Consumer action){
        try(java.util.stream.Stream<?> opened=stream){opened.forEach(action);}
    }
    private static final class Scan {final AtomicBoolean busy=new AtomicBoolean();final AtomicInteger revision=new AtomicInteger();}
    private static File backupRoot()throws Exception{return (File)Class.forName("com.package.Ha").getField("c").get(null);}
    public static boolean deferBackups(Object manager){
        if(rawScan.get())return false;
        Scan state=scans.computeIfAbsent(manager,k->new Scan());state.revision.incrementAndGet();
        scheduleScan(manager,state);return true;
    }
    private static void scheduleScan(Object manager,Scan state){
        if(!state.busy.compareAndSet(false,true))return;
        int revision=state.revision.get();
        BACKUPS.execute(()->{
            List<?> rows=null;File folder=null;Throwable failure=null;
            try {
                folder=backupRoot();Object shadow=manager.getClass().getConstructor().newInstance();
                rawScan.set(true);call(shadow,"D",void.class,new Class<?>[0]);
                rows=new ArrayList<>((List<?>)field(shadow,"b"));
            }catch(Throwable error){failure=error;}finally{rawScan.remove();}
            List<?> prepared=rows;File captured=folder;Throwable error=failure;
            fx(()->{
                try {
                    if(error!=null)error(field(manager,"A"),error);
                    else if(revision==state.revision.get()&&Objects.equals(captured,backupRoot())){
                        ((ObservableList)field(manager,"b")).setAll(prepared);backupCount(manager);
                    }else if(revision==state.revision.get())state.revision.incrementAndGet();
                }catch(Exception problem){error(null,problem);}
                finally{state.busy.set(false);if(revision!=state.revision.get())scheduleScan(manager,state);}
            });
        });
    }
    private static void backupCount(Object manager)throws Exception {
        Label total=(Label)field(manager,"m");if(total!=null)total.setText("Tổng số: "+((List<?>)field(manager,"b")).size());
        TableView<?> table=(TableView<?>)field(manager,"A");if(table!=null)table.refresh();
    }
    private static Path path(Object row)throws Exception{return (Path)call(row,"anyValidIdentifierName",Path.class,new Class<?>[0]);}
    private static Object snapshot(Object row)throws Exception{
        String[] values=new String[8];
        String[] getters={"L","anyValidIdentifierName","D","G","c","I","F","K"};
        for(int i=0;i<getters.length;i++)values[i]=(String)call(row,getters[i],String.class,new Class<?>[0]);
        return row.getClass().getConstructor(int.class,String.class,String.class,String.class,String.class,String.class,String.class,String.class,String.class)
                .newInstance(call(row,"D",int.class,new Class<?>[0]),values[0],values[1],values[2],values[3],values[4],values[5],values[6],values[7]);
    }
    private static void validateBackup(Path source)throws Exception {
        Path base=backupRoot().toPath().toRealPath();Path actual=source.toRealPath();
        if(actual.equals(base)||!actual.startsWith(base))throw new IOException("Backup nằm ngoài thư mục đã chọn");
    }
    public static void archiveSelected(Object manager,TableView<?> table){editSelected(manager,table,false);}
    public static void deleteSelected(Object manager,TableView<?> table){editSelected(manager,table,true);}
    private static void editSelected(Object manager,TableView<?> table,boolean delete){
        List<?> selected=new ArrayList<>(table.getSelectionModel().getSelectedItems());
        if(selected.isEmpty()||table.isDisabled())return;
        if(delete){
            if(!confirmation.approve(table,selected.size()))return;
        }
        table.setDisable(true);
        BACKUPS.execute(()->{
            List<Object> completed=new ArrayList<>();Throwable failure=null;
            for(Object row:selected)try {
                Path source=path(row);validateBackup(source);
                if(delete)method(manager.getClass(),"D",void.class,Path.class).invoke(null,source);
                else call(manager,"L",void.class,new Class<?>[]{row.getClass()},row);
                completed.add(row);
            }catch(Throwable problem){failure=problem instanceof InvocationTargetException?problem.getCause():problem;break;}
            Throwable error=failure;
            fx(()->{try{
                ((List<?>)field(manager,"b")).removeAll(completed);table.getSelectionModel().clearSelection();backupCount(manager);
                if(error!=null)error(table,error);
            }catch(Exception problem){error(table,problem);}finally{table.setDisable(false);deferBackups(manager);}});
        });
    }
    public static void rename(Object manager,Object row,String proposed){
        if(row==null)return;
        try {
            TableView<?> table=(TableView<?>)field(manager,"A");
            if(table!=null&&table.isDisabled())return;
            String name=(String)method(manager.getClass(),"anyValidIdentifierName",String.class,String.class).invoke(null,proposed);
            Path source=path(row);Object detached=snapshot(row);if(table!=null)table.setDisable(true);
            BACKUPS.execute(()->{
                try {
                    validateBackup(source);Path base=backupRoot().toPath();Path dest=base.resolve(name);
                    if(!source.equals(dest)){
                        dest=(Path)method(manager.getClass(),"anyValidIdentifierName",Path.class,Path.class,String.class).invoke(null,base,name);
                        try{Files.move(source,dest,StandardCopyOption.ATOMIC_MOVE);}catch(AtomicMoveNotSupportedException e){Files.move(source,dest);}
                    }
                    Path target=dest;
                    // Write the renamed backup's metadata from an unbound snapshot.
                    // The visible row's properties are updated only on FX below.
                    for(String setter:new String[]{"I","K"})call(detached,setter,void.class,new Class<?>[]{String.class},target.getFileName().toString());
                    call(detached,"D",void.class,new Class<?>[]{String.class},target.toString());
                    call(detached,"D",void.class,new Class<?>[0]);
                    fx(()->{try{
                        for(String setter:new String[]{"I","K"})call(row,setter,void.class,new Class<?>[]{String.class},target.getFileName().toString());
                        call(row,"D",void.class,new Class<?>[]{String.class},target.toString());
                    }catch(Exception failure){error(table,failure);}finally{if(table!=null)table.setDisable(false);deferBackups(manager);}});
                }catch(Throwable failure){fx(()->{if(table!=null)table.setDisable(false);error(table,failure);deferBackups(manager);});}
            });
        }catch(Exception failure){error(null,failure);}
    }
}
