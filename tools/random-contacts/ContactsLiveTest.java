package com.example.fxproject.ext;

import com.android.ddmlib.*;
import java.util.concurrent.TimeUnit;

/** Exercise the post-Change component on a connected device without running Change/Format Data. */
public final class ContactsLiveTest {
    public static void main(String[] args) throws Exception {
        if (args.length != 4 || !"--run".equals(args[2]) || !"--allow-contact-reset".equals(args[3])) throw new IllegalArgumentException("Explicit device selection and consent flags are required before ADB starts.");
        AndroidDebugBridge.init(false);
        try {
            AndroidDebugBridge bridge = AndroidDebugBridge.createBridge(args[0], false);
            long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(20);
            IDevice selected = null;
            do {
                for (IDevice device : bridge.getDevices()) if (device.getSerialNumber().equals(args[1]) && device.isOnline()) selected = device;
                if (selected == null) Thread.sleep(200);
            } while (selected == null && System.nanoTime() < deadline);
            if (selected == null) throw new IllegalStateException("Target device not online");
            SyntheticContacts.committed();
            SyntheticContacts.ready(selected);
            SyntheticContacts.ready(selected);
            SyntheticContacts.end();
            System.out.println("PASS actual packaged APK installation and generation; duplicate ready call skipped");
        } finally { AndroidDebugBridge.terminate(); }
    }
}
