import java.nio.file.*;
import java.util.zip.*;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;

public final class PatchMetadata {
    static final String CLASS = "com/example/fxproject/ext/RecoveryTransaction";
    static final String EXTRA = " system_root/system/product/etc/otistx/wallpaper.png system_root/system/product/etc/wallpaper.png";

    public static void main(String[] args) throws Exception {
        ClassNode cls = new ClassNode();
        try (ZipFile jar = new ZipFile(args[0])) {
            new ClassReader(jar.getInputStream(jar.getEntry(CLASS + ".class"))).accept(cls, 0);
        }
        String script = Files.readString(Paths.get(args[2])).replace("\r\n", "\n").trim();
        int paths = 0, commit = 0;
        for (MethodNode method : cls.methods) {
            if (method.name.equals("paths") && method.desc.equals("()Ljava/lang/String;")) {
                for (AbstractInsnNode instruction : method.instructions.toArray()) if (instruction.getOpcode() == Opcodes.ARETURN) {
                    InsnList code = new InsnList();
                    code.add(new LdcInsnNode(EXTRA));
                    code.add(new MethodInsnNode(Opcodes.INVOKEVIRTUAL, "java/lang/String", "concat", "(Ljava/lang/String;)Ljava/lang/String;", false));
                    method.instructions.insertBefore(instruction, code); paths++;
                }
            }
            if (method.name.equals("commit")) for (AbstractInsnNode instruction : method.instructions.toArray()) if (instruction instanceof InvokeDynamicInsnNode) {
                InvokeDynamicInsnNode concat = (InvokeDynamicInsnNode) instruction;
                for (int i = 0; i < concat.bsmArgs.length; i++) if (concat.bsmArgs[i] instanceof String && ((String) concat.bsmArgs[i]).contains(": > $d/applied.sha;")) {
                    String recipe = (String) concat.bsmArgs[i];
                    if (recipe.contains("SOC_PLATFORM=")) throw new IllegalStateException("Already patched");
                    if (!recipe.contains("org[.]elixir[.]")) throw new IllegalStateException("Previous properties cleanup missing");
                    concat.bsmArgs[i] = recipe.replace(": > $d/applied.sha;", ": > $d/applied.sha;\n" + script + "\n");
                    commit++;
                }
            }
        }
        if (paths != 1 || commit != 1) throw new IllegalStateException("Unexpected hook counts: " + paths + ", " + commit);
        ClassWriter writer = new ClassWriter(ClassWriter.COMPUTE_MAXS); cls.accept(writer);
        Path target = Paths.get(args[1]).resolve(CLASS + ".class"); Files.createDirectories(target.getParent()); Files.write(target, writer.toByteArray());
        System.out.println("PASS: SoC metadata/wallpaper migration inserted before commit hashing; both assets added to snapshot");
    }
}
