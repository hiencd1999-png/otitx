package com.otistx.profile;

import java.util.Objects;
import java.util.function.Supplier;

/** Consumer entry point. One view pins one snapshot for all reads in a logical operation. */
public final class ProfileResolver {
    private final ProfileCore core;
    public ProfileResolver(ProfileCore core) { this.core=Objects.requireNonNull(core); }
    public View capture() { return new View(core.snapshot()); }
    public final class View {
        public final ProfileCore.Snapshot snapshot;
        private View(ProfileCore.Snapshot snapshot) { this.snapshot=snapshot; }
        public Object read(String property,String source,Supplier<Object> unmodifiedValue) {
            return core.resolve(snapshot,property,source,unmodifiedValue);
        }
    }
}
