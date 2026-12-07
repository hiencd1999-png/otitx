package com.otistx.profile;

import android.system.Os;
import android.system.OsConstants;
import android.util.AtomicFile;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.channels.*;

/** Private system_server-owned DE directory; never expose its files directly to apps. */
public final class AndroidStore implements AtomicStore {
    private final File root;
    private final RandomAccessFile owner;
    private final FileLock lock;
    public AndroidStore(File directory) throws IOException {
        if (!directory.isDirectory() && !directory.mkdirs()) throw new IOException("CANNOT_CREATE_PROFILE_STORE");
        root=directory.getCanonicalFile();
        try { Os.chmod(root.getPath(),0700); } catch (Exception e) { throw new IOException("STORE_PERMISSION_FAILURE",e); }
        owner=new RandomAccessFile(new File(root,"writer.lock"),"rw");
        FileLock acquired;
        try { acquired=owner.getChannel().tryLock(); }
        catch(IOException | RuntimeException e) {owner.close();throw e;}
        if(acquired==null){owner.close();throw new IOException("STORE_ALREADY_OPEN");}
        lock=acquired;
    }
    private AtomicFile file(String key) throws IOException {
        if(!key.matches("[a-zA-Z0-9_.-]{1,180}") || key.equals("writer.lock") || key.endsWith(".bak") || key.endsWith(".new")) throw new IOException("INVALID_STORE_KEY");
        File f=new File(root,key);
        if(!f.getCanonicalFile().equals(f.getAbsoluteFile())) throw new IOException("SYMLINK_STORE_KEY");
        return new AtomicFile(f);
    }
    @Override public String read(String key) throws IOException {
        AtomicFile f=file(key);
        try(InputStream in=f.openRead();ByteArrayOutputStream out=new ByteArrayOutputStream()) {
            byte[] b=new byte[4096];int n;
            while((n=in.read(b))!=-1){if(out.size()+n>Json.MAX_BYTES)throw new IOException("STORE_FILE_TOO_LARGE");out.write(b,0,n);}
            return new String(out.toByteArray(),StandardCharsets.UTF_8);
        } catch(FileNotFoundException e) {
            if(f.getBaseFile().exists() || new File(f.getBaseFile().getPath()+".bak").exists()) throw e;
            return null;
        }
    }
    @Override public void write(String key,String value) throws IOException {
        byte[] bytes=value.getBytes(StandardCharsets.UTF_8);
        if(bytes.length>Json.MAX_BYTES)throw new IOException("STORE_FILE_TOO_LARGE");
        AtomicFile f=file(key);FileOutputStream out=null;
        try {
            out=f.startWrite();Os.fchmod(out.getFD(),0600);out.write(bytes);out.getFD().sync();
            f.finishWrite(out);out=null;
            FileDescriptor parent=Os.open(root.getPath(),OsConstants.O_RDONLY,0);
            try {Os.fsync(parent);} finally {Os.close(parent);}
            // Verify the visible committed bytes; do not silently report an unsuccessful replacement.
            if(!value.equals(read(key)))throw new IOException("ATOMIC_FILE_READBACK_MISMATCH");
        } catch(Exception e) {
            if(out!=null)f.failWrite(out);
            if(e instanceof IOException)throw (IOException)e;
            throw new IOException("PROFILE_WRITE_FAILURE",e);
        }
    }
    @Override public void close() throws IOException {try{lock.release();}finally{owner.close();}}
}
