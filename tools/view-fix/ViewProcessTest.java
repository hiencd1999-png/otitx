package com.example.fxproject.ext;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.TimeUnit;

public final class ViewProcessTest {
    static void require(boolean value, String message) { if (!value) throw new AssertionError(message); }
    static Process child(String mode) throws Exception {
        return new ProcessBuilder(System.getProperty("java.home") + "/bin/java.exe", "-cp",
                System.getProperty("java.class.path"), Child.class.getName(), mode).redirectErrorStream(true).start();
    }
    public static void main(String[] args) throws Exception {
        List<String> cmd = ViewProcess.command(Arrays.asList("scrcpy.exe", "-s", "current-serial",
                "--turn-screen-off", "--no-audio", "--window-title=old-serial", "--max-size=2048"));
        require(!cmd.contains("--turn-screen-off"), "physical screen must stay visible");
        require(cmd.contains("--window-title=OtisTX View | current-serial"), "current ADB serial in title");
        require(cmd.contains("--no-audio") && cmd.contains("--max-size=2048"), "preserve unrelated parameters");
        ByteArrayOutputStream earlyLog = new ByteArrayOutputStream();
        ViewProcess.LoggedProcess early = new ViewProcess.LoggedProcess(child("fail"), earlyLog);
        require(early.waitFor(5, TimeUnit.SECONDS), "child should exit early");
        String error = new String(early.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        require(early.exitValue() == 7 && error.contains("EXPECTED-EARLY-ERROR"), "preserve startup error and exit status");
        require(earlyLog.toString("UTF-8").contains("EXPECTED-EARLY-ERROR"), "retain startup error in log");
        ByteArrayOutputStream streamLog = new ByteArrayOutputStream();
        ViewProcess.LoggedProcess stream = new ViewProcess.LoggedProcess(child("stream"), streamLog);
        require(!stream.waitFor(1, TimeUnit.MILLISECONDS), "simulate live process launch");
        require(stream.pid() == stream.child.pid() && stream.toHandle().pid() == stream.pid(), "preserve child PID and handle");
        require(stream.waitFor(10, TimeUnit.SECONDS), "output pipe must not block the child");
        require(stream.drained.await(3, TimeUnit.SECONDS), "log drain should finish");
        require(stream.exitValue() == 0 && streamLog.toString("UTF-8").contains("EXPECTED-END"), "retain all live output");
        ViewProcess.LoggedProcess failedLog = new ViewProcess.LoggedProcess(child("stream"), new OutputStream() {
            @Override public void write(int value) throws IOException { throw new IOException("simulated full disk"); }
        });
        require(!failedLog.waitFor(1, TimeUnit.MILLISECONDS), "simulate live process with failing log");
        require(failedLog.waitFor(10, TimeUnit.SECONDS) && failedLog.exitValue() == 0, "logging failure must not block View");
        require(failedLog.drained.await(3, TimeUnit.SECONDS), "failed logging must still drain output");
        System.out.println("PASS: View arguments, early errors, PID delegation, large output, full-disk logging failure");
    }
    public static final class Child {
        public static void main(String[] args) {
            if ("fail".equals(args[0])) { System.out.println("EXPECTED-EARLY-ERROR"); System.exit(7); }
            for (int i = 0; i < 20000; i++) System.out.println("LIVE-OUTPUT-" + i);
            System.out.println("EXPECTED-END");
        }
    }
}
