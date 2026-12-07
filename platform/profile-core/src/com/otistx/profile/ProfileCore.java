package com.otistx.profile;

import java.io.IOException;
import java.util.*;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Supplier;

/** Snapshot authority, reboot-only transition and persistent failed-boot recovery. */
public final class ProfileCore {
    public static final class Snapshot {
        public final String mode, bootSession, reason, policySha256;
        public final long generation;
        public final boolean safeMode;
        private final Profile profile;
        private Snapshot(Profile p, long generation, boolean safe, String reason, String session, String policyHash) {
            profile=p; this.generation=generation; safeMode=safe; this.reason=reason; bootSession=session;
            policySha256=policyHash;
            mode = p == null ? "REAL_DEVICE" : "PROFILE";
        }
        public String profileId() { return profile == null ? null : profile.id; }
        public Long profileVersion() { return profile == null ? null : profile.version; }
        public Object expected(String path) { return profile == null ? null : profile.expected(path); }
        public String json() { return Json.canonical(Json.fields("mode",mode,"profile", profile==null?null:profile.reference(),"generation",generation,"safe_mode",safeMode,"reason",reason,"boot_session",bootSession,"policy_sha256",policySha256)); }
    }
    private final AtomicStore store;
    private final ProfileDb db;
    private final Policy policy;
    private final String session = UUID.randomUUID().toString();
    private final AtomicReference<Snapshot> current = new AtomicReference<>();
    private Map<String,Object> state;
    private boolean writable = true;
    private boolean bootComplete;

    public ProfileCore(AtomicStore store, Policy policy) { this.store=store; db=new ProfileDb(store); this.policy=policy; }
    public ProfileDb database() { return db; }
    public synchronized Snapshot boot(boolean forceSafeMode) {
        if (current.get()!=null) throw new IllegalStateException("ALREADY_BOOTED");
        Profile profile=null; String reason="REAL_DEVICE_REQUESTED"; boolean safe=forceSafeMode;
        try {
            String raw=store.read("state.json");
            state=raw==null?fresh():new TreeMap<>(Json.object(raw));
            validateState(state);
            if (Boolean.TRUE.equals(state.get("boot_in_progress"))) { safe=true; reason="PREVIOUS_BOOT_INCOMPLETE"; }
            else if (Boolean.TRUE.equals(state.get("safe_mode"))) { safe=true; reason="SAFE_MODE_LATCHED"; }
            else if (forceSafeMode) reason="SAFE_MODE_REQUESTED";
            if (!safe && state.get("desired")!=null) {
                profile=db.get(Json.map(state.get("desired")));
                List<String> errors=policy.validate(profile);
                if (!errors.isEmpty()) throw new IllegalArgumentException(String.join("; ",errors));
                reason="PROFILE_SNAPSHOT_LOADED";
            }
        } catch (IOException | RuntimeException e) {
            state=fresh(); safe=true; profile=null; reason=recoveryReason(e);
        }
        state.put("safe_mode",safe);
        if (safe) state.put("desired",null);
        state.put("boot_in_progress",true); state.put("boot_session",session);
        try { save(state); }
        catch (IOException e) { writable=false; safe=true; profile=null; reason="RECOVERY_STATE_NOT_DURABLE"; }
        Snapshot snapshot=new Snapshot(profile,Json.integer(state,"generation"),safe,reason,session,policy.sha256);
        current.set(snapshot); return snapshot;
    }
    private static Map<String,Object> fresh() {
        return Json.fields("schema_version",1,"generation",0,"desired",null,"previous",null,"safe_mode",false,"boot_in_progress",false,"boot_session","none");
    }
    private static String recoveryReason(Exception error) {
        String message=String.valueOf(error.getMessage()).replaceAll("[\\r\\n]"," ");
        return "RECOVERY: "+error.getClass().getSimpleName()+": "+message.substring(0,Math.min(160,message.length()));
    }
    private static void validateState(Map<String,Object> s) {
        Json.keys(s,"schema_version","generation","desired","previous","safe_mode","boot_in_progress","boot_session");
        if (Json.integer(s,"schema_version")!=1 || Json.integer(s,"generation")<0) throw new IllegalArgumentException("INVALID_STATE_VERSION");
        for (String k:new String[]{"safe_mode","boot_in_progress"}) if (!(s.get(k) instanceof Boolean)) throw new IllegalArgumentException("INVALID_STATE_FLAG");
        Json.string(s,"boot_session");
        for (String k:new String[]{"desired","previous"}) if (s.get(k)!=null) {
            Map<String,Object> ref=Json.map(s.get(k)); Json.keys(ref,"id","version","sha256");
            Json.string(ref,"id"); Json.integer(ref,"version");
            if (!Json.string(ref,"sha256").matches("[0-9a-f]{64}")) throw new IllegalArgumentException("INVALID_STATE_HASH");
        }
    }
    private void save(Map<String,Object> candidate) throws IOException { store.write("state.json",Json.canonical(candidate)); }
    private void readyToWrite() {
        if (current.get()==null) throw new IllegalStateException("NOT_BOOTED");
        if (!writable) throw new IllegalStateException("RECOVERY_STATE_NOT_DURABLE");
        if (!bootComplete) throw new IllegalStateException("BOOT_NOT_CONFIRMED");
    }
    public synchronized String requestActivation(Map<String,Object> reference) throws IOException {
        readyToWrite();
        if (current.get().safeMode) throw new IllegalStateException("SAFE_MODE_LATCHED_USE_REAL_MODE_FIRST");
        Profile profile=db.get(reference);
        List<String> errors=policy.validate(profile);
        if (!errors.isEmpty()) throw new IllegalArgumentException(String.join("; ",errors));
        schedule(profile.reference(),false); return "REBOOT_REQUIRED";
    }
    public synchronized String requestRealDeviceMode() throws IOException { readyToWrite(); schedule(null,false); return "REBOOT_REQUIRED"; }
    public synchronized String requestSafeMode() throws IOException { readyToWrite(); schedule(null,true); return "REBOOT_REQUIRED"; }
    public synchronized String requestRollback() throws IOException {
        readyToWrite();
        Object previous=state.get("previous");
        if (previous==null) return requestRealDeviceMode();
        return requestActivation(Json.map(previous));
    }
    private void schedule(Map<String,Object> desired,boolean safe) throws IOException {
        Map<String,Object> next=new TreeMap<>(state);
        next.put("previous",snapshot().profile==null?null:snapshot().profile.reference()); next.put("desired",desired); next.put("safe_mode",safe);
        next.put("generation",Math.addExact(Json.integer(state,"generation"),1));
        try { save(next); state=next; }
        catch (IOException e) { writable=false; throw e; }
        // Deliberately do not mutate the snapshot observed by existing consumers this boot.
    }
    public synchronized void bootCompleted(String bootSession) throws IOException {
        if (current.get()==null || !session.equals(bootSession)) throw new IllegalArgumentException("STALE_BOOT_SESSION");
        if (!writable) throw new IllegalStateException("RECOVERY_STATE_NOT_DURABLE");
        Map<String,Object> next=new TreeMap<>(state); next.put("boot_in_progress",false);
        try { save(next); state=next; bootComplete=true; }
        catch (IOException e) { writable=false; throw e; }
    }
    public Snapshot snapshot() {
        Snapshot s=current.get(); if (s==null) throw new IllegalStateException("NOT_BOOTED"); return s;
    }
    public synchronized String statusJson() {
        return Json.canonical(Json.fields("snapshot",Json.object(snapshot().json()),"desired",writable?state.get("desired"):null,"last_known_desired",state.get("desired"),"selection_state",writable?"DURABLE":"UNCERTAIN_REOPEN_REQUIRED","boot_complete",bootComplete,"store_writable",writable,"transition","REBOOT_REQUIRED","verification","CORE_ONLY_NOT_DEVICE_VERIFIED"));
    }
    /** Call once per logical operation with a captured snapshot, never independently reload files. */
    public Object resolve(Snapshot snapshot,String property,String source,Supplier<Object> realValue) {
        Objects.requireNonNull(snapshot);
        if (snapshot.profile!=null && policy.virtualized(property,source)) {
            Object value=snapshot.expected(property); if (value!=null) return value;
        }
        return realValue.get();
    }
}
