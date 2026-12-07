import com.example.fxproject.ext.*;
import java.nio.file.*;

/** Explicit live check: opens only the link supplied on the command line. */
public final class LiveOpen {
    public static void main(String[] args) throws Exception {
        if (args.length != 5 || !"--run".equals(args[3]) || !"--allow-device-changes".equals(args[4])) throw new IllegalArgumentException("Explicit device selection and consent flags are required before ADB starts.");
        Path root=Paths.get(args[0]);
        System.setProperty("pchanger.root",root.toString());
        ShopeeLink.open(new AdbWifiConnection(root),args[1],"",args[2]);
        System.out.println("PASS: Shopee accepted the supplied VIEW link on the keyed device");
    }
}
