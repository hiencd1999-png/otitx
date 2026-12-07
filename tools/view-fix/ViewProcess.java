package com.example.fxproject.ext;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.time.Instant;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;

/** Keep the device visible and retain scrcpy output without blocking its pipe. */
public final class ViewProcess {
    private ViewProcess() {}

    static List<String> command(List<String> original) {
        List<String> result = new ArrayList<>();
        String serial = null;
        for (int i = 0; i < original.size(); i++) {
            String value = original.get(i);
            if ("-s".equals(value) && i + 1 < original.size()) serial = original.get(i + 1);
            if ("--turn-screen-off".equals(value) || "--power-off-on-close".equals(value)) continue;
            if (value.startsWith("--window-title=")) continue;
            if ("--window-title".equals(value)) { i++; continue; }
            result.add(value);
        }
        if (serial != null) result.add("--window-title=OtisTX View | " + serial);
        return result;
    }

    public static Process start(ProcessBuilder builder) throws IOException {
        List<String> original = builder.command();
        if (original.isEmpty()) return builder.start();
        String exe = new File(original.get(0)).getName();
        if (!"scrcpy.exe".equalsIgnoreCase(exe) && !"scrcpy".equalsIgnoreCase(exe)) return builder.start();
        builder.command(command(original)).redirectErrorStream(true);
        OutputStream log = OutputStream.nullOutputStream();
        try {
            Path root = Paths.get(System.getProperty("pchanger.root", System.getProperty("user.dir")));
            Path folder = root.resolve("data/extended/logs/view");
            Files.createDirectories(folder);
            String id = System.currentTimeMillis() + "-" + UUID.randomUUID().toString().substring(0, 8);
            log = Files.newOutputStream(folder.resolve("view-" + id + ".log"), StandardOpenOption.CREATE_NEW);
            log.write((Instant.now() + " " + builder.command() + System.lineSeparator()).getBytes(StandardCharsets.UTF_8));
            log.flush();
        } catch (IOException error) {
            try { log.close(); } catch (IOException ignored) {}
            log = OutputStream.nullOutputStream();
            System.err.println("OtisTX View: cannot create diagnostic log: " + error.getMessage());
        }
        try {
            return new LoggedProcess(builder.start(), log);
        } catch (IOException error) {
            try { log.close(); } catch (IOException ignored) {}
            throw error;
        }
    }

    static final class LoggedProcess extends Process {
        final Process child;
        final OutputStream log;
        final InputStream input;
        final AtomicBoolean draining = new AtomicBoolean();
        final CountDownLatch drained = new CountDownLatch(1);
        volatile boolean logEnabled = true;

        LoggedProcess(Process child, OutputStream log) {
            this.child = child;
            this.log = log;
            input = new FilterInputStream(child.getInputStream()) {
                @Override public int read() throws IOException {
                    int value = in.read();
                    if (value >= 0) writeLog(new byte[]{(byte) value}, 0, 1);
                    else closeLog();
                    return value;
                }
                @Override public int read(byte[] buffer, int offset, int length) throws IOException {
                    int size = in.read(buffer, offset, length);
                    if (size > 0) writeLog(buffer, offset, size);
                    else if (size < 0) closeLog();
                    return size;
                }
            };
        }

        void writeLog(byte[] bytes, int offset, int length) {
            if (!logEnabled) return;
            try { log.write(bytes, offset, length); log.flush(); }
            catch (IOException error) {
                closeLog();
                System.err.println("OtisTX View: diagnostic write failed: " + error.getMessage());
            }
        }

        void closeLog() {
            logEnabled = false;
            try { log.close(); } catch (IOException ignored) {}
        }

        void drain() {
            if (!draining.compareAndSet(false, true)) return;
            Thread reader = new Thread(() -> {
                try { input.transferTo(OutputStream.nullOutputStream()); }
                catch (IOException error) { System.err.println("OtisTX View log: " + error.getMessage()); }
                finally {
                    closeLog();
                    drained.countDown();
                }
            }, "OtisTX-View-log-" + child.pid());
            reader.setDaemon(true);
            reader.start();
        }

        @Override public boolean waitFor(long timeout, TimeUnit unit) throws InterruptedException {
            boolean exited = child.waitFor(timeout, unit);
            // The original launcher reads early errors only when this returns true.
            if (!exited) drain();
            return exited;
        }
        @Override public int waitFor() throws InterruptedException { return child.waitFor(); }
        @Override public InputStream getInputStream() { return input; }
        @Override public InputStream getErrorStream() { return child.getErrorStream(); }
        @Override public OutputStream getOutputStream() { return child.getOutputStream(); }
        @Override public int exitValue() { return child.exitValue(); }
        @Override public boolean isAlive() { return child.isAlive(); }
        @Override public long pid() { return child.pid(); }
        @Override public ProcessHandle toHandle() { return child.toHandle(); }
        @Override public boolean supportsNormalTermination() { return child.supportsNormalTermination(); }
        @Override public void destroy() { child.destroy(); }
        @Override public Process destroyForcibly() { child.destroyForcibly(); return this; }
        @Override public CompletableFuture<Process> onExit() { return child.onExit().thenApply(p -> this); }
    }
}
