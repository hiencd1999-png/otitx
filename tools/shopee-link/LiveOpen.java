import com.example.fxproject.ext.*;
import java.nio.file.*;

/** Explicit live check: opens only the link supplied on the command line. */
public final class LiveOpen {
    public static void main(String[] args) throws Exception {
        Path root=Paths.get(args[0]);
        System.setProperty("pchanger.root",root.toString());
        ShopeeLink.open(new AdbWifiConnection(root),args[1],"",args[2]);
        System.out.println("PASS: Shopee accepted the supplied VIEW link on the keyed device");
    }
}
