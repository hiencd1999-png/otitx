import java.nio.file.*;
import java.util.zip.*;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;

public final class PatchView {
    public static void main(String[] args) throws Exception {
        String name = "com/package/J.class";
        ClassNode node = new ClassNode();
        try (ZipFile jar = new ZipFile(args[0])) {
            new ClassReader(jar.getInputStream(jar.getEntry(name))).accept(node, 0);
        }
        int patched = 0;
        for (MethodNode method : node.methods) {
            if (!method.desc.equals("(Ljava/util/List;Ljava/io/File;)Lcom/package/E;")) continue;
            for (AbstractInsnNode instruction : method.instructions.toArray()) {
                if (!(instruction instanceof MethodInsnNode)) continue;
                MethodInsnNode call = (MethodInsnNode) instruction;
                if (call.owner.equals("java/lang/ProcessBuilder") && call.name.equals("start") && call.desc.equals("()Ljava/lang/Process;")) {
                    call.setOpcode(Opcodes.INVOKESTATIC);
                    call.owner = "com/example/fxproject/ext/ViewProcess";
                    call.desc = "(Ljava/lang/ProcessBuilder;)Ljava/lang/Process;";
                    patched++;
                }
            }
        }
        if (patched != 1) throw new IllegalStateException("Expected one View launch hook, found " + patched);
        ClassWriter writer = new ClassWriter(0);
        node.accept(writer);
        Path target = Paths.get(args[1]).resolve(name);
        Files.createDirectories(target.getParent());
        Files.write(target, writer.toByteArray());
        System.out.println("View hook patched: " + patched);
    }
}
