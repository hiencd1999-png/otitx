package com.otistx.profile;

import android.os.Build;
import android.util.Log;
import java.io.File;
import java.io.IOException;
import java.util.function.Supplier;

/** Called by ROM-owned lifecycle, before consumers are allowed to observe a profile. */
public final class AndroidBootstrap implements AutoCloseable {
    private AndroidStore store;
    private ProfileCore core;
    private String failure;
    public synchronized void start(File privateDeviceEncryptedDirectory, String baselineJson,
            String romOwnedMatrixJson, boolean recoverySafeModeRequested) {
        if (core!=null || failure!=null) throw new IllegalStateException("BOOTSTRAP_ALREADY_STARTED");
        try {
            if (Build.VERSION.SDK_INT!=32) throw new IllegalStateException("REQUIRES_REVIEWED_API_32_ROM");
            Policy policy=new Policy(baselineJson,romOwnedMatrixJson);
            store=new AndroidStore(privateDeviceEncryptedDirectory);
            core=new ProfileCore(store,policy);
            core.boot(recoverySafeModeRequested);
        } catch (Exception e) {
            failure="PROFILE_CORE_DISABLED: "+e.getClass().getSimpleName();
            Log.e("OtisTXProfile",failure,e);
            if(store!=null)try{store.close();}catch(IOException close){Log.e("OtisTXProfile","Store close failed",close);}
            store=null;core=null;
            // Legacy hooks must also be gated by this disabled state in the ROM integration.
        }
    }
    public synchronized void onBootCompleted() {
        if(core==null)return;
        try {core.bootCompleted(core.snapshot().bootSession);}
        catch(Exception e){Log.e("OtisTXProfile","Boot acknowledgment failed; next boot enters recovery",e);}
    }
    public synchronized ProfileCore core() {
        if(core==null)throw new IllegalStateException(failure==null?"BOOTSTRAP_NOT_STARTED":failure);
        return core;
    }
    public synchronized Object resolve(ProfileCore.Snapshot operationSnapshot,String property,String source,Supplier<Object> unmodifiedValue) {
        if(core==null)return unmodifiedValue.get();
        return core.resolve(operationSnapshot,property,source,unmodifiedValue);
    }
    @Override public synchronized void close() throws IOException {if(store!=null){store.close();store=null;core=null;failure="CLOSED";}}
}
