import java.nio.file.*;
import java.util.zip.*;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;

public final class PatchRendering {
    static final String HELPER="com/example/fxproject/ext/UiRendering";
    static ClassNode read(ZipFile jar,String name)throws Exception {
        ClassNode node=new ClassNode();
        new ClassReader(jar.getInputStream(jar.getEntry(name+".class"))).accept(node,0);return node;
    }
    static void write(ClassNode node,Path folder)throws Exception {
        ClassWriter writer=new ClassWriter(ClassWriter.COMPUTE_MAXS);node.accept(writer);
        Path file=folder.resolve(node.name+".class");Files.createDirectories(file.getParent());Files.write(file,writer.toByteArray());
    }
    public static void main(String[] args)throws Exception {
        try(ZipFile jar=new ZipFile(args[0])) {
            Path folder=Paths.get(args[1]);
            ClassNode app=read(jar,"com/example/fxproject/HelloApplication");
            int cache=0,hint=0,style=0,fill=0;
            for(MethodNode method:app.methods) if(method.name.equals("start")&&method.desc.equals("(Ljavafx/stage/Stage;)V")) {
                for(AbstractInsnNode instruction:method.instructions.toArray()) {
                    if(instruction instanceof MethodInsnNode) {
                        MethodInsnNode call=(MethodInsnNode)instruction;
                        if(call.name.equals("setCache")&&call.desc.equals("(Z)V")) {
                            InsnList disable=new InsnList();disable.add(new InsnNode(Opcodes.POP));disable.add(new InsnNode(Opcodes.ICONST_0));
                            method.instructions.insertBefore(call,disable);cache++;
                        }
                    }
                    if(instruction instanceof FieldInsnNode) {
                        FieldInsnNode field=(FieldInsnNode)instruction;
                        if(field.owner.equals("javafx/scene/CacheHint")&&field.name.equals("SPEED")){field.name="DEFAULT";hint++;}
                        if(field.owner.equals("javafx/stage/StageStyle")&&field.name.equals("TRANSPARENT")){field.name="UNDECORATED";style++;}
                        if(field.owner.equals("javafx/scene/paint/Color")&&field.name.equals("TRANSPARENT")) {
                            method.instructions.set(field,new MethodInsnNode(Opcodes.INVOKESTATIC,HELPER,"background","()Ljavafx/scene/paint/Color;",false));fill++;
                        }
                    }
                }
            }
            if(cache!=1||hint!=1||style!=1||fill!=1)throw new IllegalStateException("Startup ABI changed: "+cache+"/"+hint+"/"+style+"/"+fill);
            write(app,folder);
            ClassNode identity=read(jar,"com/example/fxproject/ext/DesktopIdentity");
            int stageHooks=0;
            for(MethodNode method:identity.methods) if(method.name.equals("apply")&&method.desc.equals("(Ljavafx/stage/Stage;)V"))
                for(AbstractInsnNode instruction:method.instructions.toArray()) if(instruction.getOpcode()==Opcodes.RETURN) {
                    InsnList hook=new InsnList();hook.add(new VarInsnNode(Opcodes.ALOAD,0));
                    hook.add(new MethodInsnNode(Opcodes.INVOKESTATIC,HELPER,"apply",method.desc,false));
                    method.instructions.insertBefore(instruction,hook);stageHooks++;
                }
            if(stageHooks<1)throw new IllegalStateException("Missing branding hook");write(identity,folder);
            ClassNode links=read(jar,"com/example/fxproject/ext/ShopeeLinkUi");
            int cardHooks=0;
            for(MethodNode method:links.methods) if(method.name.equals("attach"))
                for(AbstractInsnNode instruction:method.instructions.toArray()) if(instruction.getOpcode()==Opcodes.RETURN) {
                    InsnList hook=new InsnList();hook.add(new VarInsnNode(Opcodes.ALOAD,0));
                    hook.add(new MethodInsnNode(Opcodes.INVOKESTATIC,HELPER,"card","(Ljavafx/scene/layout/VBox;)V",false));
                    method.instructions.insertBefore(instruction,hook);cardHooks++;
                }
            if(cardHooks<1)throw new IllegalStateException("Missing card hook");write(links,folder);
            System.out.println("PASS opaque stage, direct rendering, stage/card hooks; original internal compatibility constants retained");
        }
    }
}
