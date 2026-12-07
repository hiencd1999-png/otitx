package com.example.fxproject.ext;

import javafx.application.Platform;
import javafx.scene.control.*;
import javafx.stage.Stage;
import java.lang.reflect.Field;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;

/** Snapshot values on FX; serialize configuration and export files on one IO queue. */
public final class AsyncProfiles {
    private static final ExecutorService FILES=Executors.newSingleThreadExecutor(r->{Thread t=new Thread(r,"otis-profile-file");t.setDaemon(true);return t;});
    interface Store { Properties load(Path root)throws Exception;void save(Path root,Properties p)throws Exception; }
    static Store store=new Store(){
        public Properties load(Path root)throws Exception{return PreparedProfile.load(root);}
        public void save(Path root,Properties p)throws Exception{PreparedProfile.save(root,p);}
    };
    private static Object field(Object ui,String name)throws Exception{Field f=ui.getClass().getDeclaredField(name);f.setAccessible(true);return f.get(ui);}
    private static void setField(Object ui,String name,Object value)throws Exception{Field f=ui.getClass().getDeclaredField(name);f.setAccessible(true);f.set(ui,value);}
    private static void waiting(Object ui)throws Exception{((Stage)field(ui,"window")).getScene().getRoot().setDisable(true);}
    private static void finish(Object ui,Exception failure,String text){
        try{((Stage)field(ui,"window")).getScene().getRoot().setDisable(false);((TextArea)field(ui,"status")).setText(failure==null?text:"Không hoàn tất: "+failure.getMessage());}
        catch(Exception error){error.printStackTrace();}
    }
    public static Properties initialLoad(Path root,Object ui)throws Exception {
        waiting(ui);
        FILES.execute(()->{
            try{
                Properties p=AutomaticProfiles.template(store.load(root),System.currentTimeMillis());
                Platform.runLater(()->{
                    try{
                        String[][] checks={{"automatic","changeInfo.randomize"},{"date","install.enabled"},{"step","step.enabled"},{"gps","gps.enabled"},{"kernel","kernel.enabled"},{"display","display.enabled"},{"perPackage","install.perPackage"},{"shared","step.shared"}};
                        for(String[] entry:checks)((CheckBox)field(ui,entry[0])).setSelected(Boolean.parseBoolean(p.getProperty(entry[1])));
                        String[][] texts={{"min","install.minDays"},{"max","install.maxDays"},{"base","step.base"},{"release","kernel.release"},{"kernelVersion","kernel.version"},{"builder","kernel.builder"},{"width","display.width"},{"height","display.height"},{"dpi","display.dpi"}};
                        for(String[] entry:texts)((TextField)field(ui,entry[0])).setText(p.getProperty(entry[1]));
                        double rate=Double.parseDouble(p.getProperty("step.perSecond"));
                        ((ComboBox<?>)field(ui,"mode")).getSelectionModel().select(rate==0?0:rate>=2.1?2:1);
                        ((TextField)field(ui,"hours")).setText(Double.toString(Double.parseDouble(p.getProperty("kernel.uptimeBaseMillis"))/3600000));
                        Map<String,TextField> gps=(Map<String,TextField>)field(ui,"gpsFields");
                        for(Map.Entry<String,TextField> entry:gps.entrySet())if(p.containsKey("gps."+entry.getKey()))entry.getValue().setText(p.getProperty("gps."+entry.getKey()));
                        finish(ui,null,"Đã nạp cấu hình. ChangeInfo sẽ "+(Boolean.parseBoolean(p.getProperty("changeInfo.randomize"))?"tự tạo hồ sơ ngẫu nhiên mới.":"dùng hồ sơ cố định đã lưu."));
                    }catch(Exception error){finish(ui,error,"");}
                });
            }catch(Exception failure){Platform.runLater(()->finish(ui,failure,""));}
        });
        return null; // Let the original constructor display defaults until the read completes.
    }
    public static void save(Path root,Properties values,Object ui)throws Exception {
        Properties snapshot=new Properties();snapshot.putAll(values);Object previous=field(ui,"prepared");waiting(ui);
        FILES.execute(()->{
            try{store.save(root,snapshot);Platform.runLater(()->{
                try{Properties preview=(Properties)field(ui,"prepared");finish(ui,null,(preview==null?"":Profiles.describe(preview)+"\n")+"Đã lưu cấu hình.");}
                catch(Exception failure){finish(ui,failure,"");}
            });}
            catch(Exception failure){Platform.runLater(()->{try{setField(ui,"prepared",previous);}catch(Exception ignored){}finish(ui,failure,"");});}
        });
    }
    public static Path export(Path target,byte[] content,OpenOption[] options,Object ui)throws Exception {
        byte[] snapshot=content.clone();waiting(ui);
        FILES.execute(()->{
            try{Files.write(target,snapshot,options);Platform.runLater(()->finish(ui,null,"Đã xuất: "+target));}
            catch(Exception failure){Platform.runLater(()->finish(ui,failure,""));}
        });return target;
    }
    public static Path append(Path target,CharSequence content,OpenOption[] options){
        String snapshot=content.toString();
        if(!Platform.isFxApplicationThread()){
            try{return OtisTXLog.writeString(target,snapshot,options);}catch(java.io.IOException failure){throw new java.io.UncheckedIOException(failure);}
        }
        FILES.execute(()->{try{OtisTXLog.writeString(target,snapshot,options);}catch(Exception failure){failure.printStackTrace();}});return target;
    }
}
