package com.example.fxproject.ext;

/** Initialize the desktop renderer before JavaFX starts. */
public final class OriginalLauncher {
    public static void main(String[] args) throws Throwable {
        // Avoid D3D artifacts on Windows popup/layered surfaces. An explicit JVM
        // override remains available for diagnostics; device View is a separate process.
        if (System.getProperty("prism.order") == null) System.setProperty("prism.order", "sw");
        System.out.println("[OtisTX UI] version=1.1 renderer=" + System.getProperty("prism.order"));
        try {
            Class.forName("com.example.fxproject.HelloApplication").getMethod("main",String[].class).invoke(null,(Object)args);
        } catch (java.lang.reflect.InvocationTargetException error) { throw error.getCause(); }
    }
}
