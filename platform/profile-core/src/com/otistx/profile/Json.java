package com.otistx.profile;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.google.gson.stream.JsonReader;
import com.google.gson.stream.JsonToken;
import java.io.IOException;
import java.io.StringReader;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;

/** Strict JSON, duplicate rejection and deterministic representation for content hashes. */
public final class Json {
    private static final Gson GSON = new GsonBuilder().disableHtmlEscaping().serializeNulls().create();
    public static final int MAX_BYTES = 262144;
    private Json() {}
    public static Map<String,Object> object(String text) {
        if (text.getBytes(StandardCharsets.UTF_8).length > MAX_BYTES) throw new IllegalArgumentException("JSON_TOO_LARGE");
        try (JsonReader reader = new JsonReader(new StringReader(text))) {
            reader.setLenient(false);
            Object value = read(reader, 0);
            if (reader.peek() != JsonToken.END_DOCUMENT) throw new IllegalArgumentException("TRAILING_JSON");
            return map(value);
        } catch (IOException e) { throw new IllegalArgumentException("INVALID_JSON", e); }
    }
    private static Object read(JsonReader r, int depth) throws IOException {
        if (depth > 24) throw new IllegalArgumentException("JSON_TOO_DEEP");
        switch (r.peek()) {
            case BEGIN_OBJECT:
                Map<String,Object> m = new TreeMap<>(); r.beginObject();
                while (r.hasNext()) {
                    String key = r.nextName();
                    if (m.containsKey(key)) throw new IllegalArgumentException("DUPLICATE_KEY: " + key);
                    m.put(key, read(r, depth + 1));
                }
                r.endObject(); return Collections.unmodifiableMap(m);
            case BEGIN_ARRAY:
                List<Object> a = new ArrayList<>(); r.beginArray();
                while (r.hasNext()) a.add(read(r, depth + 1));
                r.endArray(); return Collections.unmodifiableList(a);
            case STRING: return r.nextString();
            case NUMBER: return new BigDecimal(r.nextString());
            case BOOLEAN: return r.nextBoolean();
            case NULL: r.nextNull(); return null;
            default: throw new IllegalArgumentException("INVALID_JSON_TOKEN");
        }
    }
    @SuppressWarnings("unchecked") public static Map<String,Object> map(Object o) {
        if (!(o instanceof Map)) throw new IllegalArgumentException("EXPECTED_OBJECT");
        return (Map<String,Object>)o;
    }
    public static String string(Map<String,Object> m, String key) {
        Object v = m.get(key);
        if (!(v instanceof String) || ((String)v).trim().isEmpty()) throw new IllegalArgumentException("EXPECTED_STRING: " + key);
        return (String)v;
    }
    public static long integer(Map<String,Object> m, String key) {
        Object v = m.get(key);
        if (!(v instanceof Number)) throw new IllegalArgumentException("EXPECTED_INTEGER: " + key);
        try { return new BigDecimal(v.toString()).longValueExact(); }
        catch (ArithmeticException e) { throw new IllegalArgumentException("EXPECTED_INTEGER: " + key); }
    }
    public static void keys(Map<String,Object> m, String... allowed) {
        Set<String> names = new HashSet<>(Arrays.asList(allowed));
        for (String key : m.keySet()) if (!names.contains(key)) throw new IllegalArgumentException("UNKNOWN_FIELD: " + key);
    }
    public static String encode(Object o) { return GSON.toJson(o); }
    public static String canonical(Object o) { return encode(object(encode(o))); }
    public static String hash(String text) {
        try {
            byte[] hash = MessageDigest.getInstance("SHA-256").digest(text.getBytes(StandardCharsets.UTF_8));
            StringBuilder s = new StringBuilder();
            for (byte b : hash) s.append(String.format(Locale.ROOT, "%02x", b & 255));
            return s.toString();
        } catch (Exception e) { throw new IllegalStateException(e); }
    }
    public static Map<String,Object> fields(Object... pairs) {
        Map<String,Object> m = new TreeMap<>();
        for (int i = 0; i < pairs.length; i += 2) m.put((String)pairs[i], pairs[i+1]);
        return m;
    }
}
