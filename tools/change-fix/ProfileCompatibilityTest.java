import com.example.fxproject.ext.PreparedProfile;
import java.util.Properties;

/** Read the resource through the actual class used by manual and automatic Change. */
public final class ProfileCompatibilityTest {
    public static void main(String[] args) throws Exception {
        Properties profile = new Properties();
        profile.setProperty("schema", "1");
        String preflight = PreparedProfile.preflightScript(profile);
        String writer = PreparedProfile.script(profile);
        for (String script : new String[]{preflight, writer}) {
            if (!script.contains("50189effb34bdb24200b79e5782967c1b3e9b407c653fb53e66118ec59864328")
                || !script.contains("92518a063045940ef1d6ae375e371578617ea602f241a19dd234da35013d721c")
                || !script.contains("$SYSTEM/framework/framework.jar"))
                throw new AssertionError("Missing compatibility guard in actual Change script");
        }
        if (preflight.contains("PROFILE=/tmp/PchangerExtra.properties") || preflight.contains("rollback_profile"))
            throw new AssertionError("Preflight crossed the profile write boundary");
        if (!writer.contains("rollback_profile") || !writer.contains("PCHANGER_PREPARED_OK"))
            throw new AssertionError("Profile transaction missing");
        System.out.println("PASS: actual PreparedProfile loads both hashes for preflight and writer; transaction preserved");
    }
}
