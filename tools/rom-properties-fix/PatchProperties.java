import java.nio.file.*;
import java.util.zip.*;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;

public final class PatchProperties {
    static final String CLASS = "com/example/fxproject/ext/RecoveryTransaction";
    static final String EXTRA = " system_root/system/product/etc/build.prop system_root/system/product/build.prop";

    public static void main(String[] args) throws Exception {
        ClassNode cls = new ClassNode();
        try (ZipFile jar = new ZipFile(args[0])) {
            new ClassReader(jar.getInputStream(jar.getEntry(CLASS + ".class"))).accept(cls, 0);
        }
        boolean inspect = args.length > 3 && args[3].equals("--inspect");
        String cleanup = Files.readString(Paths.get(args[2])).replace("\r\n", "\n").trim();
        int paths = 0, commit = 0;
        for (MethodNode method : cls.methods) {
            if (!inspect && method.name.equals("paths") && method.desc.equals("()Ljava/lang/String;")) {
                for (AbstractInsnNode instruction : method.instructions.toArray()) {
                    if (instruction.getOpcode() == Opcodes.ARETURN) {
                        InsnList code = new InsnList();
                        code.add(new LdcInsnNode(EXTRA));
                        code.add(new MethodInsnNode(Opcodes.INVOKEVIRTUAL, "java/lang/String", "concat", "(Ljava/lang/String;)Ljava/lang/String;", false));
                        method.instructions.insertBefore(instruction, code);
                        paths++;
                    }
                }
            }
            if (method.name.equals("commit")) for (AbstractInsnNode instruction : method.instructions.toArray()) {
                if (instruction instanceof InvokeDynamicInsnNode) {
                    InvokeDynamicInsnNode concat = (InvokeDynamicInsnNode) instruction;
                    for (int i = 0; i < concat.bsmArgs.length; i++) {
                        if (concat.bsmArgs[i] instanceof String && ((String) concat.bsmArgs[i]).contains(": > $d/applied.sha;")) {
                            String recipe = (String) concat.bsmArgs[i];
                            if (inspect) {
                                Files.writeString(Paths.get(args[1]), recipe.replace("\u0001", "'TEST MODEL'"));
                            } else {
                                String init = ": > $d/applied.sha;";
                                String hash = "sha256sum $p >> $d/applied.sha;";
                                if (recipe.indexOf(init) != recipe.lastIndexOf(init) || recipe.indexOf(hash) < 0 || recipe.indexOf(hash) != recipe.lastIndexOf(hash))
                                    throw new IllegalStateException("Unknown commit recipe");
                                concat.bsmArgs[i] = recipe.replace(hash, "").replace(init, init + "\n" + cleanup + "\n");
                            }
                            commit++;
                        }
                    }
                }
            }
        }
        if (commit != 1 || (!inspect && paths != 1)) throw new IllegalStateException("Unexpected transaction hooks: " + paths + ", " + commit);
        if (!inspect) {
            ClassWriter writer = new ClassWriter(ClassWriter.COMPUTE_MAXS);
            cls.accept(writer);
            Path target = Paths.get(args[1]).resolve(CLASS + ".class");
            Files.createDirectories(target.getParent());
            Files.write(target, writer.toByteArray());
        }
        System.out.println("PASS: transaction snapshot covers product properties; commit recipe inspected/patched");
    }
}
