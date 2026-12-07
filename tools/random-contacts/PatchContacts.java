import java.nio.file.*;
import java.util.zip.*;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;

public final class PatchContacts {
    static final String HOOK = "com/example/fxproject/ext/SyntheticContacts";
    public static void main(String[] args) throws Exception {
        int committed = 0, ready = 0, end = 0;
        try (ZipFile jar = new ZipFile(args[0])) {
            for (String simple : new String[]{"RecoveryTransaction", "AutoChange"}) {
                String name = "com/example/fxproject/ext/" + simple;
                ClassNode node = new ClassNode();
                new ClassReader(jar.getInputStream(jar.getEntry(name + ".class"))).accept(node, 0);
                for (MethodNode method : node.methods) {
                    if (simple.equals("RecoveryTransaction") && method.name.equals("commit")) {
                        for (AbstractInsnNode instruction : method.instructions.toArray()) {
                            if (!(instruction instanceof MethodInsnNode)) continue;
                            MethodInsnNode call = (MethodInsnNode) instruction;
                            AbstractInsnNode prev = instruction.getPrevious();
                            if (call.owner.endsWith("/ChangeDiagnostics") && call.name.equals("sessionEvent")
                                    && prev instanceof LdcInsnNode && "COMMIT_OK".equals(((LdcInsnNode) prev).cst)) {
                                method.instructions.insert(instruction, new MethodInsnNode(Opcodes.INVOKESTATIC, HOOK, "committed", "()V", false));
                                committed++;
                            }
                        }
                    }
                    if (simple.equals("RecoveryTransaction") && method.name.equals("bootReady")) {
                        for (AbstractInsnNode instruction : method.instructions.toArray()) if (instruction.getOpcode() == Opcodes.ARETURN) {
                            InsnList hook = new InsnList();
                            hook.add(new InsnNode(Opcodes.DUP));
                            hook.add(new MethodInsnNode(Opcodes.INVOKESTATIC, HOOK, "ready", "(Lcom/android/ddmlib/IDevice;)V", false));
                            method.instructions.insertBefore(instruction, hook);
                            ready++;
                        }
                    }
                    if (simple.equals("AutoChange") && method.name.equals("end") && method.desc.equals("()V")) {
                        method.instructions.insert(new MethodInsnNode(Opcodes.INVOKESTATIC, HOOK, "end", "()V", false));
                        end++;
                    }
                }
                ClassWriter writer = new ClassWriter(ClassWriter.COMPUTE_MAXS);
                node.accept(writer);
                Path dest = Paths.get(args[1]).resolve(name + ".class");
                Files.createDirectories(dest.getParent());
                Files.write(dest, writer.toByteArray());
            }
        }
        if (committed != 1 || ready != 1 || end != 1) throw new IllegalStateException("Unexpected hook sites: " + committed + "/" + ready + "/" + end);
        System.out.println("PASS contacts hooks: commit=1 bootReady=1 cleanup=1");
    }
}
