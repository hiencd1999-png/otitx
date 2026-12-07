package com.example.fxproject.ext;

import com.android.ddmlib.*;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.regex.*;

/** One batch on the same Change worker after commit and successful Android boot. */
public final class SyntheticContacts {
    private static final ThreadLocal<State> CURRENT = new ThreadLocal<>();
    static final class State {
        final String token = UUID.randomUUID().toString().replace("-", "");
        boolean done;
    }
    public static void committed() { CURRENT.set(new State()); }
    public static void end() { CURRENT.remove(); }

    public static void ready(IDevice device) {
        State state = CURRENT.get();
        if (state == null || state.done) return;
        if (device == null || !device.isOnline()) throw new IllegalStateException("Change đã áp dụng; chưa thể tạo danh bạ vì Android chưa online");
        try {
            Path root = Paths.get(System.getProperty("pchanger.root", System.getProperty("user.dir")));
            Path folder = root.resolve("data/extended/contacts");
            Files.createDirectories(folder);
            Path local = Files.createTempFile(folder, "contacts-helper-", ".apk");
            try {
                try (InputStream in = SyntheticContacts.class.getResourceAsStream("/com/example/fxproject/ext/contacts-helper.apk")) {
                    if (in == null) throw new IOException("Missing contacts runtime resource");
                    Files.copy(in, local, StandardCopyOption.REPLACE_EXISTING);
                }
                device.installPackage(local.toString(), true, "-g");
                CollectingOutputReceiver receiver = new CollectingOutputReceiver();
                String command = "am broadcast --receiver-foreground -n com.otistx.contacts/.GenerateReceiver --es action generate --es token " + state.token;
                device.executeShellCommand(command, receiver, 90000);
                String output = receiver.getOutput();
                Matcher result = Pattern.compile("OTISTX_CONTACTS_OK token=" + state.token + " count=(\\d+) ").matcher(output);
                if (!result.find()) throw new IOException("Contacts provider did not confirm completion: " + output);
                int count = Integer.parseInt(result.group(1));
                if (count < 30 || count > 50) throw new IOException("Invalid contacts count: " + count);
                state.done = true;
                ChangeDiagnostics.sessionEvent("CONTACTS_OK count=" + count + " token=" + state.token);
                System.out.println("[OtisTX] Đã tạo " + count + " liên hệ giả lập sau Change.");
            } finally { Files.deleteIfExists(local); }
        } catch (Exception error) {
            ChangeDiagnostics.sessionFailure(error);
            throw new IllegalStateException("Change đã áp dụng nhưng tạo danh bạ giả thất bại: " + error.getMessage(), error);
        }
    }
}
