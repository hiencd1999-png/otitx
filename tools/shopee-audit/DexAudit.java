import com.google.gson.Gson;
import org.jf.dexlib2.*;
import org.jf.dexlib2.dexbacked.DexBackedDexFile;
import org.jf.dexlib2.iface.*;
import org.jf.dexlib2.iface.instruction.*;
import org.jf.dexlib2.iface.reference.*;
import java.nio.file.*;
import java.io.*;
import java.util.*;

/** Read-only DEX reference inventory; does not execute application code. */
public final class DexAudit {
    static String json(Gson gson, Object value) {
        String raw=gson.toJson(value); StringBuilder text=new StringBuilder();
        for(int i=0;i<raw.length();i++) { char ch=raw.charAt(i); if(Character.isSurrogate(ch))text.append(String.format("\\u%04x",(int)ch)); else text.append(ch); }
        return text.toString();
    }
    static String category(Reference ref) {
        if (ref instanceof FieldReference) {
            FieldReference f=(FieldReference)ref;
            if (f.getDefiningClass().equals("Landroid/os/Build;") || f.getDefiningClass().equals("Landroid/os/Build$VERSION;")) return "build";
        }
        if (!(ref instanceof MethodReference)) return null;
        MethodReference m=(MethodReference)ref;
        String c=m.getDefiningClass(), n=m.getName();
        if ((c.equals("Ljava/lang/Runtime;") && n.equals("exec")) || (c.equals("Ljava/lang/ProcessBuilder;") && (n.equals("<init>") || n.equals("start")))) return "shell";
        if (c.equals("Landroid/os/SystemProperties;")) return "properties";
        if (c.startsWith("Landroid/provider/Settings$") && n.startsWith("get")) return "settings";
        if ((c.equals("Ljava/lang/System;") && n.equals("getProperty")) || (c.equals("Landroid/system/Os;") && n.equals("uname"))) return "kernel-runtime";
        if (c.startsWith("Landroid/telephony/") && (n.startsWith("get") || n.startsWith("listen") || n.startsWith("register"))) return "telephony";
        if (c.startsWith("Landroid/net/wifi/") && (n.startsWith("get") || n.startsWith("startScan"))) return "wifi";
        if (c.startsWith("Landroid/bluetooth/") && n.startsWith("get")) return "bluetooth";
        if (c.startsWith("Landroid/hardware/Sensor") && (n.startsWith("get") || n.startsWith("registerListener"))) return "sensor";
        if (c.startsWith("Landroid/hardware/camera2/") && (n.startsWith("get") || n.equals("openCamera"))) return "camera";
        if ((c.startsWith("Landroid/opengl/") || c.startsWith("Ljavax/microedition/khronos/")) && (n.contains("GetString") || n.contains("QueryString") || n.contains("GetIntegerv"))) return "gpu";
        if ((c.equals("Landroid/app/ActivityManager;") && n.equals("getMemoryInfo")) || (c.equals("Landroid/os/StatFs;") && n.startsWith("get"))) return "memory-storage";
        if (c.equals("Landroid/media/MediaDrm;") && n.startsWith("getProperty")) return "drm";
        if (c.startsWith("Landroid/location/") && (n.startsWith("get") || n.startsWith("requestLocation"))) return "location";
        if (c.equals("Landroid/content/pm/PackageManager;") && (n.startsWith("getInstalled") || n.equals("hasSystemFeature") || n.equals("getPackageInfo"))) return "packages-features";
        if ((c.equals("Ljava/lang/System;") || c.equals("Ljava/lang/Runtime;")) && (n.equals("loadLibrary") || n.equals("load"))) return "native-load";
        if (c.contains("AdvertisingIdClient") || c.contains("AppSetId")) return "advertising-appset";
        if (c.equals("Ljava/net/NetworkInterface;") && n.startsWith("get")) return "network-interface";
        return null;
    }
    static boolean interesting(String s) {
        return s.matches("(?is).*(?:getprop|/proc/|/sys/|ro[.](?:hardware|boot|board|product|soc)|android_id|gsm[.]|cpuinfo|uname|sensor|fingerprint|shpssdk|aegis|securitysdk|samsung|exynos|mali|immortalis|adreno|cortex|TracerPid).* ".trim());
    }
    public static void main(String[] args) throws Exception {
        var container=DexFileFactory.loadDexContainer(new File(args[0]), Opcodes.getDefault());
        Gson gson=new Gson(); int classes=0,methods=0,matched=0;
        try (var out=Files.newBufferedWriter(Paths.get(args[1])); var nativeOut=Files.newBufferedWriter(Paths.get(args[2]));
             Writer classOut=args.length>3?Files.newBufferedWriter(Paths.get(args[3])):Writer.nullWriter();
             Writer poolOut=args.length>4?Files.newBufferedWriter(Paths.get(args[4])):Writer.nullWriter()) {
            for (String entry:container.getDexEntryNames()) {
                DexFile dex=container.getEntry(entry).getDexFile();
                String[] keys={"ro.boot.hardware","ro.hardware","ro.product.board","ro.soc.manufacturer","ro.boot.wb.snapQB","gsm.version.ril-impl","dalvik.vm.isa.arm.variant","dalvik.vm.isa.arm64.variant","/product/etc/otistx/wallpaper.png","/product/etc/wallpaper.png"};
                if(dex instanceof DexBackedDexFile) for(StringReference ref:((DexBackedDexFile)dex).getStringReferences()) {
                    String value=ref.getString(); for(String key:keys) if(value.contains(key)) {
                        poolOut.write(json(gson,Map.of("dex",entry,"key",key,"value",value))+"\n");
                    }
                }
                for (ClassDef cls:dex.getClasses()) {
                    classes++;
                    classOut.write(entry+"\t"+cls.getType()+"\n");
                    for (Method method:cls.getMethods()) {
                        methods++;
                        if ((method.getAccessFlags() & AccessFlags.NATIVE.getValue()) !=0) {
                            nativeOut.write(json(gson,Map.of("dex",entry,"class",cls.getType(),"method",method.toString()))+"\n");
                        }
                        MethodImplementation impl=method.getImplementation(); if(impl==null)continue;
                        List<Object> calls=new ArrayList<>(), strings=new ArrayList<>(); int offset=0; boolean key=false;
                        for (Instruction instruction:impl.getInstructions()) {
                            if (instruction instanceof ReferenceInstruction) {
                                Reference ref=((ReferenceInstruction)instruction).getReference();
                                if(ref instanceof StringReference) {
                                    String value=((StringReference)ref).getString();
                                    strings.add(Map.of("offset",offset,"value",value)); if(interesting(value))key=true;
                                }
                                String cat=category(ref);
                                if(cat!=null) calls.add(Map.of("offset",offset,"category",cat,"reference",ref.toString()));
                            }
                            offset+=instruction.getCodeUnits();
                        }
                        if(!calls.isEmpty()||key) {
                            out.write(json(gson,Map.of("dex",entry,"class",cls.getType(),"method",method.toString(),"calls",calls,"strings",strings))+"\n"); matched++;
                        }
                    }
                }
                System.out.println("Indexed "+entry);
            }
        }
        System.out.println("PASS DEX inventory: "+classes+" classes, "+methods+" methods, "+matched+" relevant methods");
    }
}
