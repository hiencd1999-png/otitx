import java.io.File;
import java.lang.reflect.*;
import java.nio.file.*;
import java.util.*;

/** Exercise the real patched View launch method with the normal desktop arguments. */
public final class ViewLaunchProbe {
    public static void main(String[] args) throws Exception {
        if (args.length != 3 || !"--run".equals(args[1]) || !"--allow-device-changes".equals(args[2])) throw new IllegalArgumentException("Explicit device selection and consent flags are required before ADB starts.");
        Path root = Paths.get(System.getProperty("pchanger.root"));
        Class<?> type = Class.forName("com.package.J");
        Constructor<?> ctor = type.getDeclaredConstructors()[0];
        Object owner = ctor.newInstance(new Object[]{null, null});
        Method launch = type.getMethod("anyValidIdentifierName", List.class, File.class);
        List<String> command = Arrays.asList(root.resolve("data/vysor/scrcpy.exe").toString(),
                "-s", args[0], "--turn-screen-off", "--stay-awake", "--no-audio", "--max-size=2048",
                "--prefer-text", "--window-height=600", "--window-x=0", "--window-y=30",
                "--shortcut-mod=lctrl", "--window-title=old-serial");
        Object result = launch.invoke(owner, command, root.resolve("data/vysor").toFile());
        Field success = result.getClass().getDeclaredField("m");
        success.setAccessible(true);
        Field process = result.getClass().getDeclaredField("C");
        process.setAccessible(true);
        Process child = (Process) process.get(result);
        if (!success.getBoolean(result) || !child.isAlive()) throw new AssertionError("View did not remain running");
        System.out.println("PASS actual patched View launch; pid=" + child.pid());
        // Keep its daemon output drainer alive for the lifetime of this View.
        child.waitFor();
    }
}
