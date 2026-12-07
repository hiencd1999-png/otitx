import com.example.fxproject.ext.RecoveryTransaction;

public final class MetadataSnapshotTest {
    public static void main(String[] args) {
        String snapshot = RecoveryTransaction.beginScript();
        for (String path : new String[]{"system_root/system/product/etc/otistx/wallpaper.png", "system_root/system/product/etc/wallpaper.png"})
            if (!snapshot.contains(path)) throw new AssertionError("Wallpaper missing from rollback snapshot: " + path);
        System.out.println("PASS: actual transaction snapshot covers old and neutral wallpaper paths");
    }
}
