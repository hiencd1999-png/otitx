package com.example.fxproject.ext;

import com.android.ddmlib.*;
import java.io.*;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.regex.*;

public final class BackupOutputTest {
    private static String reply;
    private static boolean emitToken = true;
    private static int commands;
    private static final Pattern TOKEN = Pattern.compile("PCHANGER_AUTOMATION_OK_[a-f0-9]+");
    private static final List<String> logs = new ArrayList<>();

    private static void check(boolean value, String message) {
        if (!value) throw new AssertionError(message);
    }

    private static String execute(IDevice device, String command) throws Exception {
        // Exercise the real worker entry, reflection wrapper, and automation hook.
        return RecoveryTransaction.execute(device, new CollectingOutputReceiver(), command);
    }

    private static void rejected(IDevice device, String command, String text, boolean marker) throws Exception {
        reply = text;
        emitToken = marker;
        try {
            execute(device, command);
            throw new AssertionError("Accepted invalid response: " + command + " / " + text);
        } catch (IllegalStateException expected) {
            check(expected.getCause() instanceof IOException, "Lost shell validation cause: " + expected);
        }
    }

    public static void main(String[] args) throws Exception {
        String fixture = Files.readString(Paths.get(args[0]));
        IDevice device = (IDevice) Proxy.newProxyInstance(IDevice.class.getClassLoader(), new Class<?>[]{IDevice.class}, (proxy, method, values) -> {
            if (method.getName().equals("getSerialNumber")) return "FIXTURE";
            if (method.getName().equals("executeShellCommand")) {
                commands++;
                Matcher token = TOKEN.matcher((String) values[0]);
                check(token.find(), "Worker command lost checked-shell token");
                byte[] bytes = (reply + (emitToken ? "\n" + token.group() + "\n" : "")).getBytes(StandardCharsets.UTF_8);
                ((IShellOutputReceiver) values[1]).addOutput(bytes, 0, bytes.length);
                return null;
            }
            if (method.getName().equals("pullFile")) {
                Files.write(Paths.get((String) values[1]), new byte[3]);
                return null;
            }
            throw new AssertionError("Unexpected device action: " + method.getName());
        });
        AutomationHooks.begin("KEY", "FIXTURE", null, logs::add);
        try {
            if (args.length > 1 && args[1].equals("--before")) {
                rejected(device, "twrp backup D data", fixture, true);
                System.out.println("PASS: original JAR reproduces B7 false failure from the supplied log");
                return;
            }
            for (String newline : new String[]{"\n", "\r\n"}) {
                reply = fixture.replace("\r", "").replace("\n", newline);
                emitToken = true;
                String result = execute(device, "twrp backup D data");
                check(result.contains("BACKUP COMPLETED IN 14 SECONDS"), "Lost backup completion");
                check(result.contains("Failed to mount '/preload'"), "Warning hidden from caller");
            }
            reply = fixture.replace("Failed to mount '/preload' (Invalid argument)", "");
            execute(device, "twrp backup D data");
            rejected(device, "twrp backup D data", fixture, false);
            rejected(device, "twrp backup D data", fixture.replace("[BACKUP COMPLETED IN 14 SECONDS]", ""), true);
            rejected(device, "twrp backup D data", fixture.replace("[BACKUP COMPLETED IN 14 SECONDS]", "BACKUP COMPLETED"), true);
            rejected(device, "twrp backup D data", fixture.replace("'/preload'", "'/data'"), true);
            rejected(device, "twrp backup D data", fixture.replace("Invalid argument", "Permission denied"), true);
            for (String error : new String[]{"Error: digest mismatch", "Failed to create backup", "tar: failed to write", "No such file or directory"})
                rejected(device, "twrp backup D data", fixture + "\n" + error, true);
            for (String command : new String[]{"twrp restore data D", "twrp backup DP data", "twrp format data", "mount /preload", "twrp backup D data; false"})
                rejected(device, command, fixture, true);
            // Non-backup commands continue to use the original strict checker.
            reply = "ordinary output\n";
            check(execute(device, "echo ordinary").equals("ordinary output"), "Non-backup shell changed");
            try {
                RestoreFlow.verifiedOutput(fixture + "\nTOKEN\n", "TOKEN");
                throw new AssertionError("Global Restore checker was relaxed");
            } catch (IOException expected) {}
            // Exact line matching prevents a token embedded in an error line
            // from being mistaken for a successful shell status.
            try {
                BackupOutput.verifiedOutput(fixture + "\nprefixTOKENsuffix\n", "TOKEN", "twrp backup D data");
                throw new AssertionError("Partial status token accepted");
            } catch (IOException expected) {}
            try {
                AutomationHooks.check(true);
                throw new AssertionError("Completed TWRP shell alone marked PC backup saved");
            } catch (IOException expected) {}
            Path pull = Files.createTempFile("backup-byte-check-", ".tmp");
            try {
                reply = "10\n";
                try {
                    AutomationHooks.pullFile(device, "/sdcard/full", pull.toString());
                    throw new AssertionError("Partial archive download accepted");
                } catch (IOException expected) {}
            } finally { Files.deleteIfExists(pull); }
            AutomationHooks.failure(new IllegalStateException("ADB command failed", new IOException("DIGEST_FAILURE_DETAIL")));
            check(logs.stream().anyMatch(line -> line.startsWith("Worker lỗi:") && line.contains("DIGEST_FAILURE_DETAIL")), "Cause detail missing from worker log");
            try {
                AutomationHooks.check(true);
                throw new AssertionError("Worker failure swallowed");
            } catch (IOException expected) {
                check(expected.getCause().getCause().getMessage().equals("DIGEST_FAILURE_DETAIL"), "Failure cause not preserved");
            }
            check(commands == 19, "Worker scenarios did not execute: " + commands);
            System.out.println("PASS: supplied B7 log, LF/CRLF, strict success status, completion, real failures, command isolation, partial downloads, saved-state gate, cause-chain logging; " + commands + " mock ADB commands; no phone writes");
        } finally { AutomationHooks.end(); }
    }
}
