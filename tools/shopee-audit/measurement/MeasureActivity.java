package com.pchanger.measure;

import android.app.Activity;
import android.app.ActivityManager;
import android.os.Build;
import android.os.Bundle;
import android.opengl.GLES20;
import android.opengl.EGL14;
import android.opengl.EGLConfig;
import android.opengl.EGLDisplay;
import android.opengl.EGLContext;
import android.opengl.EGLSurface;
import android.hardware.Sensor;
import android.hardware.SensorManager;
import android.util.DisplayMetrics;
import android.widget.TextView;
import java.io.*;
import java.lang.reflect.*;
import java.util.*;
import java.util.concurrent.TimeUnit;
import org.json.*;

/** Own-process measurements only. No permissions, network, or third-party app access. */
public class MeasureActivity extends Activity {
    interface Read { Object get() throws Exception; }
    static JSONObject reading(Read r) {
        JSONObject j = new JSONObject();
        try { j.put("value", r.get()); j.put("status", "observed"); }
        catch (Throwable t) {
            try { j.put("status", "unverified"); j.put("error", t.toString()); } catch (Exception ignored) {}
        }
        return j;
    }
    static String text(InputStream in) throws Exception {
        ByteArrayOutputStream b = new ByteArrayOutputStream();
        byte[] buf = new byte[4096]; int n;
        while ((n = in.read(buf)) != -1) {
            b.write(buf, 0, n);
            if (b.size() > 524288) throw new IOException("Output exceeds bound");
        }
        return b.toString("UTF-8");
    }
    static String file(String path) throws Exception {
        InputStream in = new FileInputStream(path);
        try { return text(in); } finally { in.close(); }
    }
    static JSONObject command(final String... args) throws Exception {
        final Process process = new ProcessBuilder(args).start();
        final String[] result = new String[2];
        final Throwable[] errors = new Throwable[2];
        Thread stdout = new Thread(new Runnable() { public void run() {
            try { result[0] = text(process.getInputStream()); } catch (Throwable e) { errors[0] = e; }
        }});
        Thread stderr = new Thread(new Runnable() { public void run() {
            try { result[1] = text(process.getErrorStream()); } catch (Throwable e) { errors[1] = e; }
        }});
        stdout.start(); stderr.start();
        // Reflection preserves compilation against the existing API-16 SDK jar.
        boolean done = (Boolean) Process.class.getMethod("waitFor", long.class, TimeUnit.class)
            .invoke(process, 4L, TimeUnit.SECONDS);
        if (!done) process.destroy();
        stdout.join(1500); stderr.join(1500);
        JSONObject j = new JSONObject();
        j.put("argv", new JSONArray(Arrays.asList(args)));
        j.put("timedOut", !done);
        j.put("exitCode", done ? process.exitValue() : -1);
        j.put("stdout", result[0] == null ? "" : result[0]);
        j.put("stderr", result[1] == null ? "" : result[1]);
        if (errors[0] != null || errors[1] != null || stdout.isAlive() || stderr.isAlive())
            j.put("readError", "Process output incomplete");
        return j;
    }
    static JSONObject gpu() throws Exception {
        EGLDisplay display = EGL14.eglGetDisplay(EGL14.EGL_DEFAULT_DISPLAY);
        EGLContext context = EGL14.EGL_NO_CONTEXT;
        EGLSurface surface = EGL14.EGL_NO_SURFACE;
        int[] version = new int[2];
        if (!EGL14.eglInitialize(display, version, 0, version, 1)) throw new IOException("EGL initialize failed");
        try {
            EGLConfig[] configs = new EGLConfig[1]; int[] count = new int[1];
            int[] attributes = {12352, 4, 12324, 8, 12323, 8, 12322, 8, 12321, 0, 12325, 0, 12326, 0, 12327, 12344, 12344};
            if (!EGL14.eglChooseConfig(display, attributes, 0, configs, 0, 1, count, 0) || count[0] < 1)
                throw new IOException("EGL config unavailable");
            context = EGL14.eglCreateContext(display, configs[0], EGL14.EGL_NO_CONTEXT, new int[]{12440, 2, 12344}, 0);
            surface = EGL14.eglCreatePbufferSurface(display, configs[0], new int[]{12375, 1, 12374, 1, 12344}, 0);
            if (context == EGL14.EGL_NO_CONTEXT || surface == EGL14.EGL_NO_SURFACE || !EGL14.eglMakeCurrent(display, surface, surface, context))
                throw new IOException("EGL context unavailable");
            JSONObject j = new JSONObject();
            j.put("vendor", GLES20.glGetString(7936));
            j.put("renderer", GLES20.glGetString(7937));
            j.put("version", GLES20.glGetString(7938));
            j.put("extensions", GLES20.glGetString(7939));
            j.put("context", "EGL14 pbuffer ES2; config/context recipe mirrors the selected Shopee SDK helper");
            return j;
        } finally {
            EGL14.eglMakeCurrent(display, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_CONTEXT);
            if (surface != EGL14.EGL_NO_SURFACE) EGL14.eglDestroySurface(display, surface);
            if (context != EGL14.EGL_NO_CONTEXT) EGL14.eglDestroyContext(display, context);
            EGL14.eglTerminate(display);
        }
    }
    JSONObject measure() throws Exception {
        JSONObject output = new JSONObject();
        output.put("run", getIntent().getStringExtra("run"));
        output.put("uid", android.os.Process.myUid());
        output.put("pid", android.os.Process.myPid());
        output.put("targetSdk", getApplicationInfo().targetSdkVersion);
        output.put("debuggable", (getApplicationInfo().flags & 2) != 0);
        output.put("scope", "Own app process, not Shopee. No INTERNET permission. No changed return values.");
        output.put("selinux", reading(new Read() { public Object get() throws Exception { return file("/proc/self/attr/current"); }}));
        JSONObject build = new JSONObject();
        for (final String field : new String[]{"BRAND", "MODEL", "MANUFACTURER", "DEVICE", "PRODUCT", "BOARD", "HARDWARE", "SOC_MODEL", "SOC_MANUFACTURER", "FINGERPRINT"})
            build.put(field, reading(new Read() { public Object get() throws Exception { return Build.class.getField(field).get(null); }}));
        output.put("build", build);
        JSONObject properties = new JSONObject(), commands = new JSONObject();
        for (final String key : new String[]{"ro.board.platform", "ro.product.board", "ro.hardware", "ro.soc.model", "ro.soc.manufacturer"}) {
            properties.put(key, reading(new Read() { public Object get() throws Exception {
                return Class.forName("android.os.SystemProperties").getMethod("get", String.class).invoke(null, key);
            }}));
            commands.put(key, command("/system/bin/getprop", key));
        }
        output.put("properties", properties);
        output.put("nativeProperties", commands);
        output.put("gpu", reading(new Read() { public Object get() throws Exception { return gpu(); }}));
        output.put("javaCpuInfo", reading(new Read() { public Object get() throws Exception { return file("/proc/cpuinfo"); }}));
        JSONArray javaFreq = new JSONArray(), nativeFreq = new JSONArray();
        for (int i = 0; i < 8; i++) {
            final String path = "/sys/devices/system/cpu/cpu" + i + "/cpufreq/cpuinfo_max_freq";
            javaFreq.put(reading(new Read() { public Object get() throws Exception { return file(path); }}));
            nativeFreq.put(command("/system/bin/cat", path));
        }
        output.put("javaFrequencies", javaFreq);
        output.put("nativeFrequencies", nativeFreq);
        output.put("nativeCpuInfo", command("/system/bin/cat", "/proc/cpuinfo"));
        output.put("nativeUnameRelease", command("/system/bin/uname", "-r"));
        output.put("nativeUnameFull", command("/system/bin/uname", "-a"));
        output.put("javaOsVersion", reading(new Read() { public Object get() { return System.getProperty("os.version"); }}));
        output.put("javaUnameRelease", reading(new Read() { public Object get() throws Exception {
            Object uname = Class.forName("android.system.Os").getMethod("uname").invoke(null);
            return uname.getClass().getField("release").get(uname);
        }}));
        output.put("memoryTotalBytes", reading(new Read() { public Object get() {
            ActivityManager.MemoryInfo m = new ActivityManager.MemoryInfo();
            ((ActivityManager)getSystemService(ACTIVITY_SERVICE)).getMemoryInfo(m);
            return m.totalMem;
        }}));
        output.put("display", reading(new Read() { public Object get() throws Exception {
            DisplayMetrics metrics = new DisplayMetrics();
            Object d = getWindowManager().getDefaultDisplay();
            d.getClass().getMethod("getRealMetrics", DisplayMetrics.class).invoke(d, metrics);
            JSONObject j = new JSONObject();
            j.put("width", metrics.widthPixels); j.put("height", metrics.heightPixels); j.put("dpi", metrics.densityDpi);
            return j;
        }}));
        JSONArray sensors = new JSONArray();
        for (Sensor sensor : ((SensorManager)getSystemService(SENSOR_SERVICE)).getSensorList(Sensor.TYPE_ALL)) {
            JSONObject s = new JSONObject(); s.put("type", sensor.getType()); s.put("name", sensor.getName()); s.put("vendor", sensor.getVendor()); sensors.put(s);
        }
        output.put("sensorsUnscored", sensors);
        output.put("phase", "complete");
        return output;
    }
    public void onCreate(Bundle state) {
        super.onCreate(state);
        TextView status = new TextView(this);
        status.setText("Local metadata measurement — no network, no Shopee access"); setContentView(status);
        new Thread(new Runnable() { public void run() {
            JSONObject result;
            try { result = measure(); }
            catch (Throwable t) { result = new JSONObject(); try { result.put("fatalError", t.toString()); } catch (Exception ignored) {} }
            try {
                File tmp = new File(getFilesDir(), "result.tmp");
                FileOutputStream stream = new FileOutputStream(tmp);
                try { stream.write(result.toString(2).getBytes("UTF-8")); } finally { stream.close(); }
                if (!tmp.renameTo(new File(getFilesDir(), "result.json"))) throw new IOException("Cannot commit report");
            } catch (Exception error) { android.util.Log.e("LocalMeasure", "Report write failed", error); }
            runOnUiThread(new Runnable() { public void run() { finish(); }});
        }}).start();
    }
}
