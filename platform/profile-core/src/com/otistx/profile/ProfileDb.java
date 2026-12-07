package com.otistx.profile;

import java.io.IOException;
import java.util.*;

/** Immutable versions and atomic catalog. Orphaned versions after an interrupted import are safe. */
public final class ProfileDb {
    private final AtomicStore store;
    public ProfileDb(AtomicStore store) { this.store = store; }
    public synchronized Profile put(String input) throws IOException {
        Profile p = new Profile(input);
        Map<String,Object> catalog = catalog();
        String key = key(p.id,p.version);
        String existing = store.read(key);
        if (existing != null && !new Profile(existing).sha256.equals(p.sha256)) throw new IOException("IMMUTABLE_VERSION_CONFLICT");
        store.write(key,p.json);
        catalog.put(p.id+"@"+p.version,p.reference());
        store.write("catalog.json",Json.canonical(catalog));
        return p;
    }
    public synchronized Profile get(Map<String,Object> reference) throws IOException {
        Json.keys(reference,"id","version","sha256");
        String id = Json.string(reference,"id"); long version = Json.integer(reference,"version");
        Object recorded=catalog().get(id+"@"+version);
        if(recorded==null)throw new IOException("PROFILE_NOT_CATALOGED");
        Map<String,Object> committed=Json.map(recorded);
        if(!id.equals(Json.string(committed,"id")) || version!=Json.integer(committed,"version") || !Json.string(reference,"sha256").equals(Json.string(committed,"sha256")))throw new IOException("CATALOG_REFERENCE_MISMATCH");
        String data = store.read(key(id,version));
        if (data == null) throw new IOException("PROFILE_VERSION_MISSING");
        Profile p = new Profile(data);
        if (!p.id.equals(id) || p.version != version || !p.sha256.equals(Json.string(reference,"sha256"))) throw new IOException("PROFILE_HASH_MISMATCH");
        return p;
    }
    public synchronized List<Map<String,Object>> list() throws IOException {
        List<Map<String,Object>> out = new ArrayList<>();
        for (Object reference : catalog().values()) out.add(Json.map(reference));
        return Collections.unmodifiableList(out);
    }
    private Map<String,Object> catalog() throws IOException {
        String raw = store.read("catalog.json");
        return raw == null ? new TreeMap<>() : new TreeMap<>(Json.object(raw));
    }
    private static String key(String id,long version) throws IOException {
        if (!id.matches("[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}") || version < 1 || version > 2147483647L) throw new IOException("INVALID_PROFILE_REFERENCE");
        return "profile-"+id+"-"+version+".json";
    }
}
