import java.nio.file.*;
import java.util.zip.*;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;

public final class PatchShopeeLink {
    public static void main(String[] args) throws Exception {
        String owner = "com/example/fxproject/ext/DeviceWifiUi";
        ClassNode node = new ClassNode();
        try (ZipFile jar = new ZipFile(args[0])) {
            new ClassReader(jar.getInputStream(jar.getEntry(owner + ".class"))).accept(node,0);
        }
        int hooks = 0;
        for (MethodNode method : node.methods) {
            boolean install = method.name.equals("install") && method.desc.equals("(Ljavafx/stage/Stage;)V");
            boolean attach = method.name.equals("attach") && method.desc.equals("(Ljavafx/scene/layout/VBox;Lcom/android/ddmlib/IDevice;Ljava/lang/String;)V");
            if (!install && !attach) continue;
            for (AbstractInsnNode instruction : method.instructions.toArray()) {
                if (instruction instanceof MethodInsnNode && ((MethodInsnNode)instruction).owner.endsWith("/ShopeeLinkUi"))
                    throw new IllegalStateException("Shopee link hook already installed");
            }
            for (AbstractInsnNode instruction : method.instructions.toArray()) if (instruction.getOpcode() == Opcodes.RETURN) {
                InsnList hook = new InsnList(); hook.add(new VarInsnNode(Opcodes.ALOAD,0));
                if (attach) { hook.add(new VarInsnNode(Opcodes.ALOAD,1)); hook.add(new VarInsnNode(Opcodes.ALOAD,2)); }
                hook.add(new MethodInsnNode(Opcodes.INVOKESTATIC,"com/example/fxproject/ext/ShopeeLinkUi",method.name,method.desc,false));
                method.instructions.insertBefore(instruction,hook);
                hooks++;
            }
        }
        if (hooks < 2) throw new IllegalStateException("Missing UI hook sites");
        ClassWriter writer = new ClassWriter(ClassWriter.COMPUTE_MAXS); node.accept(writer);
        Path dest = Paths.get(args[1]).resolve(owner + ".class"); Files.createDirectories(dest.getParent());
        Files.write(dest,writer.toByteArray());
        System.out.println("PASS: installed Shopee field/card hooks: " + hooks);
    }
}
