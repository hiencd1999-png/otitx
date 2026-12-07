import com.example.fxproject.ext.PreparedProfile;
import com.example.fxproject.ext.RecoveryTransaction;
import com.example.fxproject.ext.RestoreFlow;
import java.nio.file.*;
import java.util.Properties;

public final class ProfileGuardTest {
    public static void main(String[] args) throws Exception {
        Properties profile = new Properties();
        profile.setProperty("schema", "1");
        for (String script : new String[]{PreparedProfile.preflightScript(profile), PreparedProfile.script(profile)}) {
            if (script.contains("org.elixir.version") || !script.contains("ro.build.version.sdk=32$")
                    || !script.contains("92518a063045940ef1d6ae375e371578617ea602f241a19dd234da35013d721c")
                    || !script.contains("$SYSTEM/framework/framework.jar") || !script.contains("$SYSTEM/lib64/libandroid_runtime.so"))
                throw new AssertionError("ROM identity guard missing or still depends on removable branding");
        }
        String snapshot = RecoveryTransaction.beginScript();
        for (String path : new String[]{"system_root/system/product/etc/build.prop", "system_root/system/product/build.prop"})
            if (!snapshot.contains(path)) throw new AssertionError("Product build.prop missing from rollback snapshot");
        RecoveryTransaction.class.getDeclaredMethods();
        if (args.length == 2) {
            String commit = Files.readString(Paths.get(args[0]));
            Files.writeString(Paths.get(args[1]), RestoreFlow.checkedShellScript(commit, "PROPERTIES_TEST_STEP_OK"));
        }
        System.out.println("PASS: actual PreparedProfile preflight/writer and transaction snapshot verified under JVM verifier");
    }
}
