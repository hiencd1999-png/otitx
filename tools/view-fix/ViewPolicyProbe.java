package com.otistx.viewcheck;

import java.lang.reflect.*;

/** Runs in a separate shell process; creates no windows and writes no device settings. */
public final class ViewPolicyProbe {
    static Field field(Class<?> type, String name) throws Exception {
        Field result = type.getDeclaredField(name);
        result.setAccessible(true);
        return result;
    }
    public static void main(String[] args) throws Exception {
        Class<?> unsafeType = Class.forName("sun.misc.Unsafe");
        Object unsafe = field(unsafeType, "theUnsafe").get(null);
        Class<?> type = Class.forName("com.android.server.wm.WindowState");
        Object window = unsafeType.getMethod("allocateInstance", Class.class).invoke(unsafe, type);
        Class<?> attrsType = Class.forName("android.view.WindowManager$LayoutParams");
        Object attrs = attrsType.getConstructor().newInstance();
        field(type, "mAttrs").set(window, attrs);
        Method method = type.getDeclaredMethod("isSecureLocked");
        method.setAccessible(true);
        String[] packages = {"com.shopee.vn", "com.shopee.vn.fake", "com.example.capturecheck"};
        for (String pkg : packages) {
            attrsType.getField("packageName").set(attrs, pkg);
            attrsType.getField("flags").setInt(attrs, 0x2000);
            boolean secure = (Boolean) method.invoke(window);
            if (secure == pkg.equals("com.shopee.vn")) throw new AssertionError("Unexpected capture policy for " + pkg + ": " + secure);
            System.out.println("PASS FLAG_SECURE package=" + pkg + " secure=" + secure);
        }
        attrsType.getField("flags").setInt(attrs, 0);
        if ((Boolean) method.invoke(window)) throw new AssertionError("Non-secure window unexpectedly protected");
        System.out.println("PASS normal window; patched services.jar verified by Android runtime");
    }
}
