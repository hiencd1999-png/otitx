package com.otistx.profile;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.*;

/** Single-writer store for host validation. Android uses AndroidStore/AtomicFile instead. */
public final class FileStore implements AtomicStore {
    private final Path root;
    private final FileChannel channel;
    private final FileLock lock;
    public FileStore(Path directory) throws IOException {
        Files.createDirectories(directory);
        root = directory.toRealPath();
        if (Files.getFileStore(root).supportsFileAttributeView("posix")) Files.setPosixFilePermissions(root, PosixFilePermissions.fromString("rwx------"));
        channel = FileChannel.open(root.resolve("writer.lock"), StandardOpenOption.CREATE,StandardOpenOption.WRITE);
        FileLock acquired;
        try { acquired = channel.tryLock(); }
        catch (IOException | RuntimeException e) { channel.close(); throw e; }
        if (acquired == null) { channel.close(); throw new IOException("STORE_ALREADY_OPEN"); }
        lock = acquired;
    }
    private Path path(String key) throws IOException {
        if (!key.matches("[a-zA-Z0-9_.-]{1,180}") || key.equals("writer.lock") || key.endsWith(".tmp")) throw new IOException("INVALID_STORE_KEY");
        Path p = root.resolve(key);
        if (Files.isSymbolicLink(p)) throw new IOException("SYMLINK_STORE_KEY");
        return p;
    }
    @Override public String read(String key) throws IOException {
        Path p = path(key);
        if (!Files.exists(p)) return null;
        if (Files.size(p) > Json.MAX_BYTES) throw new IOException("STORE_FILE_TOO_LARGE");
        return new String(Files.readAllBytes(p),StandardCharsets.UTF_8);
    }
    @Override public void write(String key, String value) throws IOException {
        byte[] data = value.getBytes(StandardCharsets.UTF_8);
        if (data.length > Json.MAX_BYTES) throw new IOException("STORE_FILE_TOO_LARGE");
        Path target = path(key);
        Path temp = Files.createTempFile(root,"otis-",".tmp");
        try {
            try (FileChannel out = FileChannel.open(temp,StandardOpenOption.WRITE)) {
                ByteBuffer bytes = ByteBuffer.wrap(data);
                while (bytes.hasRemaining()) out.write(bytes);
                out.force(true);
            }
            // No non-atomic fallback: unsupported filesystems must be reported.
            Files.move(temp,target,StandardCopyOption.ATOMIC_MOVE,StandardCopyOption.REPLACE_EXISTING);
            if (Files.getFileStore(root).supportsFileAttributeView("posix")) {
                try (FileChannel dir = FileChannel.open(root,StandardOpenOption.READ)) { dir.force(true); }
            }
        } finally { Files.deleteIfExists(temp); }
    }
    @Override public void close() throws IOException { try { lock.release(); } finally { channel.close(); } }
}
