package com.otistx.profile;

import java.time.Instant;
import java.util.*;

/** Immutable, versioned logical profile. Observation capabilities are never imported from it. */
public final class Profile {
    public static final String[] GROUPS = {"identity", "build", "os", "hardware", "cpu", "gpu", "memory", "storage", "display", "identifiers", "telephony", "wifi", "bluetooth", "network", "locale", "timezone", "system_metadata"};
    private final Map<String,Object> document;
    public final String id, name, template, json, sha256;
    public final long version;

    public Profile(String input) {
        document = Json.object(input);
        Json.keys(document, "schema_version", "profile_id", "profile_name", "profile_version", "created_at", "updated_at", "device_template", "validation_status", "target", "data");
        if (Json.integer(document, "schema_version") != 1) fail("UNSUPPORTED_SCHEMA");
        id = Json.string(document, "profile_id");
        if (!id.matches("[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}")) fail("INVALID_PROFILE_ID");
        name = Json.string(document, "profile_name");
        if (name.length() > 128) fail("PROFILE_NAME_TOO_LONG");
        version = Json.integer(document, "profile_version");
        if (version < 1 || version > 2147483647L) fail("INVALID_PROFILE_VERSION");
        template = Json.string(document, "device_template");
        if (!template.matches("[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}")) fail("INVALID_TEMPLATE_ID");
        Instant created = Instant.parse(Json.string(document, "created_at"));
        Instant updated = Instant.parse(Json.string(document, "updated_at"));
        if (updated.isBefore(created)) fail("INVALID_TIMESTAMP_ORDER");
        if (!Arrays.asList("UNVALIDATED", "VALID", "INVALID").contains(Json.string(document, "validation_status"))) fail("INVALID_VALIDATION_STATUS");
        Map<String,Object> target = Json.map(document.get("target"));
        Json.keys(target, "device", "soc", "architecture", "rom_api");
        if (!"starlte".equals(target.get("device")) || !"exynos9810".equals(target.get("soc")) || !"arm64".equals(target.get("architecture")) || Json.integer(target,"rom_api") != 32) fail("UNSUPPORTED_TARGET");
        Map<String,Object> data = Json.map(document.get("data"));
        Json.keys(data, GROUPS);
        for (String group : GROUPS) Json.map(data.get(group));
        for (String field : new String[]{"brand", "manufacturer", "model", "device", "product", "fingerprint"}) string("build",field);
        if (Json.integer(group("os"), "sdk") != 32) fail("UNSUPPORTED_OS_SDK");
        string("os", "release");
        json = Json.canonical(document); sha256 = Json.hash(json);
    }
    private static void fail(String message) { throw new IllegalArgumentException(message); }
    public Map<String,Object> group(String name) { return Json.map(Json.map(document.get("data")).get(name)); }
    public String string(String group, String field) { return Json.string(group(group), field); }
    public Object expected(String path) {
        String[] parts = path.split("\\.");
        if (parts.length != 2) throw new IllegalArgumentException("EXPECTED_GROUP_FIELD");
        return group(parts[0]).get(parts[1]);
    }
    public Map<String,Object> reference() { return Json.object(Json.encode(Json.fields("id", id, "version", version, "sha256", sha256))); }
}
