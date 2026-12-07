package com.otistx.profile;

import java.io.IOException;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.*;

/** Behavioral tests: persistence, failed boots, immutable reads and fault injection. No device access. */
public final class CoreTests {
    private static int assertions;
    private static void check(boolean ok,String label) { assertions++; if (!ok) throw new AssertionError(label); }
    interface Work { void run() throws Exception; }
    private static void rejects(String label,Work work) throws Exception {
        try { work.run(); } catch (IllegalArgumentException | IllegalStateException | IOException expected) { assertions++; return; }
        throw new AssertionError("Accepted: "+label);
    }
    static final class MemoryStore implements AtomicStore {
        final Map<String,String> files=new HashMap<>(); String fail;
        public String read(String key) { return files.get(key); }
        public void write(String key,String value) throws IOException {
            if (key.equals(fail)) throw new IOException("INJECTED_WRITE_FAILURE");
            files.put(key,value);
        }
        public void close() {}
    }
    static Map<String,Object> fixture(String id,String model) {
        Map<String,Object> data=new TreeMap<>();
        for (String group:Profile.GROUPS) data.put(group,new TreeMap<String,Object>());
        data.put("build",Json.fields("brand","test","manufacturer","Test Lab","model",model,"device","starlte","product","lab","fingerprint","test/lab/starlte:12/TEST/1:userdebug/test-keys"));
        data.put("os",Json.fields("sdk",32,"release","12"));
        data.put("cpu",Json.fields("architecture","arm64","supported_abis",Arrays.asList("arm64-v8a","armeabi-v7a")));
        return Json.fields("schema_version",1,"profile_id",id,"profile_name","TEST FIXTURE ONLY "+id,"profile_version",1,"created_at","2026-10-25T00:00:00Z","updated_at","2026-10-25T00:00:00Z","device_template","test-"+model,"validation_status","VALID","target",Json.fields("device","starlte","soc","exynos9810","architecture","arm64","rom_api",32),"data",data);
    }
    static String matrix() { return Json.encode(Json.fields("schema_version",1,"target_device","starlte","target_rom_api",32,"sources",Json.fields("build.model@java",Json.fields("capability","VIRTUALIZED","integration_status","DEVICE_VERIFIED"),"build.model@native",Json.fields("capability","OBSERVE_ONLY","integration_status","DEVICE_VERIFIED")))); }
    static Policy policy(boolean verified) {
        Map<String,Object> templates=new TreeMap<>();
        for (String model:new String[]{"A","B"}) {
            Profile p=new Profile(Json.encode(fixture("fixture-"+model,model)));
            Map<String,Object> constraints=new TreeMap<>();
            for (String group:Profile.GROUPS) for (Map.Entry<String,Object> e:p.group(group).entrySet()) constraints.put(group+"."+e.getKey(),e.getValue());
            templates.put("test-"+model,Json.fields("constraints",constraints));
        }
        return new Policy(Json.encode(Json.fields("schema_version",1,"device","starlte","rom_api",32,"verified_real_mode",verified,"templates",templates)),matrix());
    }
    static ProfileCore start(MemoryStore store,Policy policy) throws IOException {
        ProfileCore c=new ProfileCore(store,policy); c.boot(false); c.bootCompleted(c.snapshot().bootSession); return c;
    }
    static void parsing() throws Exception {
        String json=Json.encode(fixture("fixture-A","A"));
        Profile p=new Profile(json);
        check(p.sha256.equals(new Profile(" \n"+json+"\n ").sha256),"canonical hash");
        rejects("duplicate JSON",()->Json.object("{\"a\":1,\"a\":2}"));
        rejects("trailing JSON",()->Json.object("{} {}"));
        rejects("lenient JSON",()->Json.object("{a:1}"));
        rejects("fractional version",()->new Profile(json.replace("\"profile_version\":1","\"profile_version\":1.5")));
        rejects("traversal id",()->new Profile(Json.encode(fixture("../bad","A"))));
        rejects("foreign target",()->new Profile(json.replace("\"device\":\"starlte\"","\"device\":\"star2lte\"")));
        rejects("future SDK",()->new Profile(json.replace("\"sdk\":32","\"sdk\":35")));
        rejects("reverse timestamps",()->new Profile(json.replace("\"updated_at\":\"2026-10-25T00:00:00Z\"","\"updated_at\":\"2026-10-24T00:00:00Z\"")));
        Map<String,Object> bad=fixture("fixture-A","A"); bad.put("allow_unsafe",true);
        rejects("unknown top-level field",()->new Profile(Json.encode(bad)));
        rejects("mutate profile group",()->{ try {p.group("build").put("model","B");} catch(UnsupportedOperationException e){throw new IllegalArgumentException(e);} });
        check(policy(true).validate(p).isEmpty(),"fixture valid only against test policy");
        check(policy(false).validate(p).contains("REAL_BASELINE_UNVERIFIED"),"baseline trust required");
        String minimalBaseline=Json.encode(Json.fields("schema_version",1,"device","starlte","rom_api",32,"verified_real_mode",false,"templates",Json.fields()));
        rejects("malformed capability table",()->new Policy(minimalBaseline,"{\"schema_version\":1,\"target_device\":\"starlte\",\"target_rom_api\":32,\"sources\":null}"));
        rejects("foreign capability target",()->new Policy(minimalBaseline,matrix().replace("starlte","star2lte")));
        rejects("unknown source capability",()->new Policy(minimalBaseline,matrix().replace("VIRTUALIZED","MAGIC")));
        Map<String,Object> changed=fixture("fixture-A","A");
        Json.map(Json.map(changed.get("data")).get("build")).put("manufacturer","Wrong");
        check(!policy(true).validate(new Profile(Json.encode(changed))).isEmpty(),"dependency mismatch");
        changed=fixture("fixture-A","A"); Json.map(Json.map(changed.get("data")).get("wifi")).put("mac","00:00:00:00:00:00");
        check(policy(true).validate(new Profile(Json.encode(changed))).contains("UNCONSTRAINED_FIELD: wifi.mac"),"unknown override rejected");
    }
    static void lifecycle() throws Exception {
        MemoryStore s=new MemoryStore(); Policy p=policy(true); ProfileCore c=start(s,p);
        Profile a=c.database().put(Json.encode(fixture("fixture-A","A")));
        Profile b=c.database().put(Json.encode(fixture("fixture-B","B")));
        check(c.database().list().size()==2,"multiple profiles stored");
        check(c.snapshot().profileId()==null,"default real mode");
        check(c.requestActivation(a.reference()).equals("REBOOT_REQUIRED"),"explicit reboot");
        check(c.snapshot().profileId()==null,"no partial hot change");
        c=start(s,p); check(c.snapshot().profileId().equals(a.id),"A after reboot");
        ProfileCore.Snapshot captured=c.snapshot();
        ProfileResolver.View view=new ProfileResolver(c).capture();
        check(view.snapshot==captured && view.read("build.model","java",()->"REAL").equals("A"),"resolver view pins shared authority");
        check(c.resolve(captured,"build.model","java",()->"REAL").equals("A"),"verified provider override");
        check(c.resolve(captured,"build.model","native",()->"REAL").equals("REAL"),"observe-only source not overwritten");
        check(c.resolve(captured,"gpu.vendor","java",()->"REAL").equals("REAL"),"unknown source defaults real");
        c.requestActivation(b.reference());
        check(c.snapshot()==captured,"all current consumers retain identical snapshot");
        check(view.read("build.model","java",()->"REAL").equals("A"),"captured resolver view unchanged by pending activation");
        check(c.snapshot().policySha256.equals(p.sha256),"snapshot identifies immutable ROM policy");
        c=start(s,p); check(c.snapshot().profileId().equals(b.id),"B after reboot");
        c.requestRollback(); c=start(s,p); check(c.snapshot().profileId().equals(a.id),"rollback to A");
        c.requestRealDeviceMode(); c=start(s,p);
        check(c.snapshot().profileId()==null && !c.snapshot().safeMode,"explicit real mode");
        check(c.resolve(c.snapshot(),"build.model","java",()->"REAL").equals("REAL"),"real mode delegates to actual provider");
        Map<String,Object> edit=fixture("fixture-A","B");
        rejects("immutable version overwrite",()->cDatabasePut(s,Json.encode(edit)));
        edit.put("profile_version",2); c.database().put(Json.encode(edit));
        check(c.database().list().size()==3,"new version stored");
        check(c.statusJson().contains("CORE_ONLY_NOT_DEVICE_VERIFIED"),"core never claims device verification");
        rejects("stale boot session",()->new ProfileCore(s,p).bootCompleted("old"));
    }
    static void cDatabasePut(MemoryStore s,String json) throws IOException {new ProfileDb(s).put(json);}
    static void recovery() throws Exception {
        Policy p=policy(true); MemoryStore s=new MemoryStore(); ProfileCore c=start(s,p);
        Profile a=c.database().put(Json.encode(fixture("fixture-A","A"))); c.requestActivation(a.reference());
        ProfileCore interrupted=new ProfileCore(s,p); interrupted.boot(false); // no boot-complete acknowledgment
        c=start(s,p); check(c.snapshot().safeMode && c.snapshot().profileId()==null,"failed boot falls back real");
        final ProfileCore safe=c;
        rejects("safe latch activation",()->safe.requestActivation(a.reference()));
        c=start(s,p); check(c.snapshot().safeMode,"safe mode survives subsequent boots");
        c.requestRealDeviceMode(); c=start(s,p); check(!c.snapshot().safeMode,"safe latch requires explicit real transition");
        c.requestActivation(a.reference());
        s.files.put("profile-fixture-A-1.json","{broken");
        c=start(s,p); check(c.snapshot().safeMode && c.snapshot().profileId()==null,"corrupt selected profile recovery");
        s.files.put("state.json","{broken"); c=start(s,p); check(c.snapshot().safeMode,"corrupt state recovery");
        MemoryStore denied=new MemoryStore(); denied.fail="state.json";
        ProfileCore degraded=new ProfileCore(denied,p); degraded.boot(false);
        check(degraded.snapshot().safeMode,"storage failure real fallback");
        rejects("cannot confirm undurable boot",()->degraded.bootCompleted(degraded.snapshot().bootSession));
        MemoryStore untrusted=new MemoryStore(); ProfileCore u=start(untrusted,policy(false));
        Profile un=u.database().put(Json.encode(fixture("fixture-A","A")));
        rejects("imported VALID status not trusted",()->u.requestActivation(un.reference()));
        MemoryStore failed=new MemoryStore(); ProfileCore f=start(failed,p);
        Profile fp=f.database().put(Json.encode(fixture("fixture-A","A"))); String old=failed.files.get("state.json"); failed.fail="state.json";
        rejects("failed activation commit",()->f.requestActivation(fp.reference()));
        check(old.equals(failed.files.get("state.json")) && f.snapshot().profileId()==null,"failed commit preserves persisted selection and snapshot");
        rejects("uncertain write blocks further mutation",()->f.requestRealDeviceMode());
        MemoryStore early=new MemoryStore(); ProfileCore e=new ProfileCore(early,p); e.boot(false);
        final ProfileCore notReady=e;
        rejects("no changes before boot acknowledged",()->notReady.requestRealDeviceMode());
        e.bootCompleted(e.snapshot().bootSession); e.requestSafeMode();
        e=start(early,p); check(e.snapshot().safeMode,"explicit safe request persisted");
        MemoryStore forced=new MemoryStore(); ProfileCore before=start(forced,p);
        Profile fa=before.database().put(Json.encode(fixture("fixture-A","A"))); before.requestActivation(fa.reference());
        ProfileCore recoveryBoot=new ProfileCore(forced,p); recoveryBoot.boot(true);
        check(recoveryBoot.snapshot().safeMode && recoveryBoot.snapshot().profileId()==null,"recovery switch bypasses selected profile");
        MemoryStore checksum=new MemoryStore(); ProfileCore cs=start(checksum,p);
        Profile cp=cs.database().put(Json.encode(fixture("fixture-A","A")));
        Map<String,Object> wrong=new TreeMap<>(cp.reference());wrong.put("sha256",String.join("",Collections.nCopies(64,"0")));
        rejects("wrong selected content hash",()->cs.requestActivation(wrong));
        MemoryStore catalogFailure=new MemoryStore(); ProfileDb db=new ProfileDb(catalogFailure);
        catalogFailure.fail="catalog.json";
        rejects("interrupted catalog import",()->db.put(Json.encode(fixture("fixture-A","A"))));
        check(db.list().isEmpty(),"orphan version not silently cataloged");
        rejects("orphan cannot be activated by guessed reference",()->db.get(new Profile(Json.encode(fixture("fixture-A","A"))).reference()));
        catalogFailure.fail=null;db.put(Json.encode(fixture("fixture-A","A")));
        check(db.list().size()==1,"interrupted import can be retried without changing version");
    }
    static void realFilesystem(Path root) throws Exception {
        Files.createDirectories(root);
        try (FileStore fs=new FileStore(root)) {
            ProfileCore c=new ProfileCore(fs,policy(true)); c.boot(false); c.bootCompleted(c.snapshot().bootSession);
            Profile a=c.database().put(Json.encode(fixture("fixture-A","A"))); c.requestActivation(a.reference());
            rejects("second writer",()->{try(FileStore second=new FileStore(root)) {second.read("state.json");throw new AssertionError("second writer accepted");}});
            rejects("path traversal",()->fs.read("../outside"));
        }
        try (FileStore fs=new FileStore(root)) {
            ProfileCore c=new ProfileCore(fs,policy(true)); c.boot(false);
            check("fixture-A".equals(c.snapshot().profileId()),"disk restart selected version");
            c.bootCompleted(c.snapshot().bootSession);
            final ProfileCore shared=c;
            ExecutorService pool=Executors.newFixedThreadPool(4);
            try {
                List<Future<Boolean>> results=new ArrayList<>();
                ProfileCore.Snapshot stable=c.snapshot();
                for(int i=0;i<16;i++) results.add(pool.submit(()->{for(int j=0;j<1000;j++) if(shared.snapshot()!=stable || !"A".equals(stable.expected("build.model"))) return false; return true;}));
                for(Future<Boolean> result:results) check(result.get(),"concurrent immutable consumer");
            } finally {pool.shutdownNow();}
        }
    }
    public static void main(String[] args) throws Exception {
        parsing(); lifecycle(); recovery(); realFilesystem(Paths.get(args[0]));
        Path contracts=Paths.get(args[1]);
        Policy shipping=new Policy(new String(Files.readAllBytes(contracts.resolve("starlte-baseline.pending.json")),StandardCharsets.UTF_8),new String(Files.readAllBytes(contracts.resolve("capability-matrix.json")),StandardCharsets.UTF_8));
        Profile fixture=new Profile(Json.encode(fixture("fixture-A","A")));
        check(shipping.validate(fixture).contains("REAL_BASELINE_UNVERIFIED"),"shipping baseline does not fabricate acceptance");
        check(!shipping.virtualized("build.model","java/Build"),"shipping matrix does not promote historical readings to verified integration");
        System.out.println("PASS: "+assertions+" assertions; parsing, policy, DB, A-B-A, failed boot, faults, disk restart, concurrency");
    }
}
