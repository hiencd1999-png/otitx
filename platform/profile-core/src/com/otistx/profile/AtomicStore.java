package com.otistx.profile;

import java.io.IOException;

/** Replace must durably commit an entire file or leave its previous contents recoverable. */
public interface AtomicStore extends AutoCloseable {
    String read(String key) throws IOException;
    void write(String key, String value) throws IOException;
    @Override void close() throws IOException;
}
