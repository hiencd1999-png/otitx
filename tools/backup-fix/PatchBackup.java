import java.nio.file.*;
import java.util.*;
import java.util.zip.*;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;

public final class PatchBackup {
    private static final String HOOK = "com/example/fxproject/ext/AutomationHooks";
    private static final String HELPER = "com/example/fxproject/ext/BackupOutput";
    private static final String VERIFY = "(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;";

    public static void main(String[] args) throws Exception {
        ClassNode cls = new ClassNode();
        try (ZipFile jar = new ZipFile(args[0])) {
            new ClassReader(jar.getInputStream(jar.getEntry(HOOK + ".class"))).accept(cls, 0);
        }
        int verify = 0, detail = 0;
        for (MethodNode method : cls.methods) {
            for (AbstractInsnNode instruction : method.instructions.toArray()) {
                if (method.name.equals("shell") && method.desc.equals("(Lcom/android/ddmlib/IDevice;Ljava/lang/String;)Ljava/lang/String;")
                        && instruction instanceof MethodInsnNode) {
                    MethodInsnNode call = (MethodInsnNode) instruction;
                    if (call.owner.equals("com/example/fxproject/ext/RestoreFlow") && call.name.equals("verifiedOutput") && call.desc.equals(VERIFY)) {
                        // The command local is taken from the actual TWRP check
                        // below, rather than assuming the decompiler's slot names.
                        Integer commandSlot = null;
                        for (AbstractInsnNode next = call.getNext(); next != null; next = next.getNext()) {
                            if (next instanceof LdcInsnNode && "twrp backup ".equals(((LdcInsnNode) next).cst)) {
                                AbstractInsnNode trim = next.getPrevious();
                                AbstractInsnNode load = trim.getPrevious();
                                if (!(trim instanceof MethodInsnNode) || !((MethodInsnNode) trim).name.equals("trim")
                                        || !(load instanceof VarInsnNode) || load.getOpcode() != Opcodes.ALOAD)
                                    throw new IllegalStateException("Unknown backup command check");
                                commandSlot = ((VarInsnNode) load).var;
                                break;
                            }
                        }
                        if (commandSlot == null) throw new IllegalStateException("Backup command local not found");
                        method.instructions.insertBefore(call, new VarInsnNode(Opcodes.ALOAD, commandSlot));
                        call.owner = HELPER;
                        call.desc = "(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;";
                        verify++;
                    } else if (call.owner.equals(HELPER) && call.name.equals("verifiedOutput")) {
                        throw new IllegalStateException("Already patched; use the current deployed artifact");
                    }
                }
                if (method.name.equals("failure") && method.desc.equals("(Ljava/lang/Throwable;)V") && instruction instanceof InvokeDynamicInsnNode) {
                    InvokeDynamicInsnNode concat = (InvokeDynamicInsnNode) instruction;
                    if (concat.desc.equals("(Ljava/lang/Throwable;)Ljava/lang/String;")) {
                        // Local 2 already contains the complete cause chain used
                        // by the existing scrcpy check. Log it instead of only the wrapper.
                        AbstractInsnNode load = concat.getPrevious();
                        if (!(load instanceof VarInsnNode) || load.getOpcode() != Opcodes.ALOAD || ((VarInsnNode) load).var != 0)
                            throw new IllegalStateException("Unknown failure logger");
                        ((VarInsnNode) load).var = 2;
                        concat.desc = "(Ljava/lang/String;)Ljava/lang/String;";
                        detail++;
                    }
                }
            }
        }
        if (verify != 1 || detail != 1) throw new IllegalStateException("Unexpected patch counts: " + verify + ", " + detail);
        ClassWriter writer = new ClassWriter(ClassWriter.COMPUTE_MAXS);
        cls.accept(writer);
        Path target = Paths.get(args[1]).resolve(HOOK + ".class");
        Files.createDirectories(target.getParent());
        Files.write(target, writer.toByteArray());
        System.out.println("PASS: one backup output hook and one cause-chain logger patched");
    }
}
