package com.otistx.profile;

import java.util.*;

/** ROM-owned allowlist. Imported profiles cannot grant themselves capabilities or trust. */
public final class Policy {
    public final String sha256;
    private final Map<String,Object> baseline;
    private final Map<String,Object> matrix;
    public Policy(String baselineJson, String matrixJson) {
        baseline = Json.object(baselineJson); matrix = Json.object(matrixJson);
        if (Json.integer(baseline,"schema_version") != 1 || Json.integer(matrix,"schema_version") != 1) throw new IllegalArgumentException("UNSUPPORTED_POLICY_SCHEMA");
        if (!"starlte".equals(baseline.get("device")) || Json.integer(baseline,"rom_api") != 32) throw new IllegalArgumentException("UNSUPPORTED_BASELINE");
        if (!(baseline.get("verified_real_mode") instanceof Boolean)) throw new IllegalArgumentException("INVALID_BASELINE_TRUST_STATE");
        for(Object template:Json.map(baseline.get("templates")).values()) {
            for(String field:Json.map(Json.map(template).get("constraints")).keySet()) validateProperty(field);
        }
        if(!"starlte".equals(matrix.get("target_device")) || Json.integer(matrix,"target_rom_api")!=32)throw new IllegalArgumentException("UNSUPPORTED_CAPABILITY_TARGET");
        for(Map.Entry<String,Object> source:Json.map(matrix.get("sources")).entrySet()) {
            String[] parts=source.getKey().split("@",-1);
            if(parts.length!=2 || parts[1].isEmpty())throw new IllegalArgumentException("INVALID_SOURCE_KEY");
            validateProperty(parts[0]);
            Map<String,Object> row=Json.map(source.getValue());
            if(!Arrays.asList("VIRTUALIZED","PARTIAL","OBSERVE_ONLY","UNSUPPORTED").contains(row.get("capability")))throw new IllegalArgumentException("INVALID_SOURCE_CAPABILITY");
            if(!Arrays.asList("NOT_CONNECTED_TO_NEW_RESOLVER","DEVICE_VERIFIED").contains(row.get("integration_status")))throw new IllegalArgumentException("INVALID_INTEGRATION_STATUS");
        }
        sha256=Json.hash(Json.canonical(Json.fields("baseline",baseline,"matrix",matrix)));
    }
    private static void validateProperty(String path) {
        String[] parts=path.split("\\.",-1);
        if(parts.length!=2 || !Arrays.asList(Profile.GROUPS).contains(parts[0]) || !parts[1].matches("[a-z][a-z0-9_]*"))throw new IllegalArgumentException("INVALID_LOGICAL_PROPERTY");
    }
    public List<String> validate(Profile p) {
        List<String> errors = new ArrayList<>();
        if (!Boolean.TRUE.equals(baseline.get("verified_real_mode"))) errors.add("REAL_BASELINE_UNVERIFIED");
        Map<String,Object> templates = Json.map(baseline.get("templates"));
        if (!templates.containsKey(p.template)) { errors.add("UNTRUSTED_TEMPLATE"); return Collections.unmodifiableList(errors); }
        Map<String,Object> template = Json.map(templates.get(p.template));
        Map<String,Object> expected = Json.map(template.get("constraints"));
        if (expected.isEmpty()) errors.add("EMPTY_TEMPLATE_CONSTRAINTS");
        for (Map.Entry<String,Object> rule : expected.entrySet()) {
            Object actual = p.expected(rule.getKey());
            if (!Objects.equals(actual,rule.getValue())) errors.add("DEPENDENCY_MISMATCH: " + rule.getKey());
        }
        if (p.group("cpu").containsKey("architecture") && !"arm64".equals(p.expected("cpu.architecture"))) errors.add("CPU_ABI_INCONSISTENT");
        if (p.group("cpu").containsKey("supported_abis")) {
            Object abis = p.expected("cpu.supported_abis");
            if (!(abis instanceof List) || ((List<?>)abis).isEmpty() || !((List<?>)abis).stream().allMatch(x -> "arm64-v8a".equals(x) || "armeabi-v7a".equals(x) || "armeabi".equals(x))) errors.add("UNSUPPORTED_ABI");
        }
        if (!p.string("build","fingerprint").startsWith(p.string("build","brand")+"/"+p.string("build","product")+"/"+p.string("build","device")+":")) errors.add("BUILD_PROFILE_INCONSISTENT");
        // Every requested override must be covered by a ROM-owned template constraint.
        // Metadata-only identity is not a system override; all other populated fields are gated.
        for (String group : Profile.GROUPS) if (!group.equals("identity")) {
            for (String field : p.group(group).keySet()) if (!expected.containsKey(group+"."+field)) errors.add("UNCONSTRAINED_FIELD: "+group+"."+field);
        }
        return Collections.unmodifiableList(errors);
    }
    public boolean virtualized(String property, String source) {
        Object row = Json.map(matrix.get("sources")).get(property+"@"+source);
        if (!(row instanceof Map)) return false;
        Map<String,Object> r = Json.map(row);
        return "VIRTUALIZED".equals(r.get("capability")) && "DEVICE_VERIFIED".equals(r.get("integration_status"));
    }
    public String matrixJson() { return Json.canonical(matrix); }
}
