import java.nio.file.*;
import java.util.*;
import java.util.zip.*;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;

public final class PatchUiTasks {
    static final String HOOK="com/example/fxproject/ext/UiTasks";
    static void guard(MethodNode method,String name,String desc,int...locals){
        InsnList code=new InsnList();for(int local:locals)code.add(new VarInsnNode(Opcodes.ALOAD,local));
        code.add(new MethodInsnNode(Opcodes.INVOKESTATIC,HOOK,name,desc,false));
        LabelNode original=new LabelNode();code.add(new JumpInsnNode(Opcodes.IFEQ,original));code.add(new InsnNode(Opcodes.RETURN));
        code.add(original);code.add(new FrameNode(Opcodes.F_SAME,0,null,0,null));method.instructions.insert(code);
    }
    static void replace(MethodNode method,String name,String desc,int...locals){
        method.instructions.clear();method.tryCatchBlocks.clear();method.localVariables=null;
        for(int local:locals)method.instructions.add(new VarInsnNode(Opcodes.ALOAD,local));
        method.instructions.add(new MethodInsnNode(Opcodes.INVOKESTATIC,HOOK,name,desc,false));
        method.instructions.add(new InsnNode(Opcodes.RETURN));
    }
    public static void main(String[] args)throws Exception{
        List<String> changed=new ArrayList<>();int refresh=0,continuation=0,main=0,card=0,drop=0,scan=0,archive=0,delete=0,rename=0,close=0;
        try(ZipFile jar=new ZipFile(args[0])){
            for(String simple:new String[]{"Oa","y","f"}){
                ClassNode cls=new ClassNode();new ClassReader(jar.getInputStream(jar.getEntry("com/package/"+simple+".class"))).accept(cls,0);
                for(MethodNode method:cls.methods){
                    if(simple.equals("Oa")&&method.name.equals("I")&&method.desc.equals("()V")){
                        guard(method,"deferRefresh","(Ljava/lang/Object;)Z",0);refresh++;
                        for(AbstractInsnNode instruction:method.instructions.toArray())if(instruction instanceof MethodInsnNode){
                            MethodInsnNode call=(MethodInsnNode)instruction;
                            if(call.owner.equals("java/util/concurrent/CompletableFuture")&&call.name.equals("thenRun")){
                                method.instructions.set(call,new MethodInsnNode(Opcodes.INVOKESTATIC,HOOK,"afterDevices","(Ljava/util/concurrent/CompletableFuture;Ljava/lang/Runnable;)Ljava/util/concurrent/CompletableFuture;",false));continuation++;
                            }
                        }
                    }
                    if(simple.equals("Oa")&&method.name.equals("c")&&method.desc.equals("()V"))
                        for(AbstractInsnNode instruction:method.instructions.toArray())if(instruction.getOpcode()==Opcodes.RETURN){
                            InsnList code=new InsnList();code.add(new VarInsnNode(Opcodes.ALOAD,0));code.add(new MethodInsnNode(Opcodes.INVOKESTATIC,HOOK,"installMain","(Ljava/lang/Object;)V",false));method.instructions.insertBefore(instruction,code);main++;
                        }
                    if(simple.equals("Oa")&&method.desc.equals("(Lcom/android/ddmlib/IDevice;Lcom/android/ddmlib/IDevice;)I"))
                        for(AbstractInsnNode instruction:method.instructions.toArray())if(instruction instanceof MethodInsnNode){
                            MethodInsnNode call=(MethodInsnNode)instruction;
                            if(call.owner.equals("com/package/Ha")&&call.desc.equals("(Lcom/android/ddmlib/IDevice;Ljava/lang/String;)Ljava/lang/String;"))
                                method.instructions.set(call,new MethodInsnNode(Opcodes.INVOKESTATIC,HOOK,"sortIdentity",call.desc,false));
                        }
                    if(simple.equals("y")&&method.name.equals("D")&&method.desc.equals("(Lcom/package/D;Ljavafx/scene/input/MouseEvent;)V")){
                        guard(method,"deferCard","(Ljava/lang/Object;Ljava/lang/Object;Ljavafx/scene/input/MouseEvent;)Z",0,1,2);card++;
                        for(AbstractInsnNode instruction:method.instructions.toArray())if(instruction instanceof MethodInsnNode){
                            MethodInsnNode call=(MethodInsnNode)instruction;
                            if(call.name.equals("isDisabled")&&call.desc.equals("()Z"))method.instructions.set(call,new MethodInsnNode(Opcodes.INVOKESTATIC,HOOK,"disabled","(Ljavafx/scene/layout/HBox;)Z",false));
                            else if(call.owner.equals("com/package/Ha")&&call.desc.equals("(Lcom/android/ddmlib/IDevice;Ljava/lang/String;)Ljava/lang/String;"))method.instructions.set(call,new MethodInsnNode(Opcodes.INVOKESTATIC,HOOK,"shell",call.desc,false));
                        }
                    }
                    if(simple.equals("y")&&method.desc.equals("(Lcom/package/D;Ljavafx/scene/input/DragEvent;)V"))
                        for(AbstractInsnNode instruction:method.instructions.toArray())if(instruction instanceof MethodInsnNode){
                            MethodInsnNode call=(MethodInsnNode)instruction;
                            if(call.owner.equals("com/package/Ha")&&call.desc.equals("(Lcom/android/ddmlib/IDevice;Ljava/lang/String;)Ljava/lang/String;")){
                                method.instructions.set(call,new MethodInsnNode(Opcodes.INVOKESTATIC,HOOK,"queuedShell",call.desc,false));drop++;
                            }
                        }
                    if(simple.equals("f")&&method.name.equals("D")&&method.desc.equals("()V")){guard(method,"deferBackups","(Ljava/lang/Object;)Z",0);scan++;}
                    if(simple.equals("f")&&method.desc.equals("(Ljavafx/scene/control/TableView;Ljavafx/event/ActionEvent;)V")){
                        boolean isArchive=false,isDelete=false;
                        for(AbstractInsnNode instruction:method.instructions.toArray())if(instruction instanceof MethodInsnNode){
                            MethodInsnNode call=(MethodInsnNode)instruction;
                            isArchive|=call.owner.equals("com/package/f")&&call.name.equals("L")&&call.desc.equals("(Lcom/package/Z;)V");
                            isDelete|=call.owner.equals("com/package/f")&&call.name.equals("D")&&call.desc.equals("(Ljava/nio/file/Path;)V");
                        }
                        if(isArchive){replace(method,"archiveSelected","(Ljava/lang/Object;Ljavafx/scene/control/TableView;)V",0,1);archive++;}
                        if(isDelete){replace(method,"deleteSelected","(Ljava/lang/Object;Ljavafx/scene/control/TableView;)V",0,1);delete++;}
                    }
                    if(simple.equals("f")&&method.name.equals("anyValidIdentifierName")&&method.desc.equals("(Lcom/package/Z;Ljava/lang/String;)V")){
                        replace(method,"rename","(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/String;)V",0,1,2);rename++;
                    }
                    if(simple.equals("f")&&method.name.equals("L")&&method.desc.equals("(Lcom/package/Z;)V"))
                        for(AbstractInsnNode instruction:method.instructions.toArray())if(instruction instanceof MethodInsnNode){
                            MethodInsnNode call=(MethodInsnNode)instruction;
                            if(call.owner.equals("java/util/stream/Stream")&&call.name.equals("forEach")){
                                method.instructions.set(call,new MethodInsnNode(Opcodes.INVOKESTATIC,HOOK,"consumeAndClose","(Ljava/util/stream/Stream;Ljava/util/function/Consumer;)V",false));close++;
                            }
                        }
                }
                ClassWriter writer=new ClassWriter(ClassWriter.COMPUTE_MAXS);cls.accept(writer);
                Path target=Paths.get(args[1]).resolve(cls.name+".class");Files.createDirectories(target.getParent());Files.write(target,writer.toByteArray());changed.add(cls.name);
            }
        }
        if(refresh!=1||continuation!=1||main!=1||card!=1||drop!=2||scan!=1||archive!=1||delete!=1||rename!=1||close!=1)
            throw new IllegalStateException("Unexpected hook counts: "+Arrays.asList(refresh,continuation,main,card,drop,scan,archive,delete,rename,close));
        int loadProfile=0,saveProfile=0,exportProfile=0,logWrite=0;
        try(ZipFile jar=new ZipFile(args[0])){
            for(String simple:new String[]{"ExtendedUi","ShopeeAutomationUi"}){
                String name="com/example/fxproject/ext/"+simple;
                ClassNode cls=new ClassNode();new ClassReader(jar.getInputStream(jar.getEntry(name+".class"))).accept(cls,0);
                for(MethodNode method:cls.methods)for(AbstractInsnNode instruction:method.instructions.toArray())if(instruction instanceof MethodInsnNode){
                    MethodInsnNode call=(MethodInsnNode)instruction;
                    String helper="com/example/fxproject/ext/AsyncProfiles";
                    if(simple.equals("ExtendedUi")&&method.name.equals("<init>")&&call.owner.endsWith("/PreparedProfile")&&call.name.equals("load")){
                        method.instructions.insertBefore(call,new VarInsnNode(Opcodes.ALOAD,0));
                        method.instructions.set(call,new MethodInsnNode(Opcodes.INVOKESTATIC,helper,"initialLoad","(Ljava/nio/file/Path;Ljava/lang/Object;)Ljava/util/Properties;",false));loadProfile++;
                    }else if(simple.equals("ExtendedUi")&&method.name.startsWith("lambda$new$")&&call.owner.endsWith("/PreparedProfile")&&call.name.equals("save")){
                        method.instructions.insertBefore(call,new VarInsnNode(Opcodes.ALOAD,0));
                        method.instructions.set(call,new MethodInsnNode(Opcodes.INVOKESTATIC,helper,"save","(Ljava/nio/file/Path;Ljava/util/Properties;Ljava/lang/Object;)V",false));saveProfile++;
                    }else if(simple.equals("ExtendedUi")&&method.name.startsWith("lambda$new$")&&call.owner.equals("java/nio/file/Files")&&call.name.equals("write")){
                        method.instructions.insertBefore(call,new VarInsnNode(Opcodes.ALOAD,0));
                        method.instructions.set(call,new MethodInsnNode(Opcodes.INVOKESTATIC,helper,"export","(Ljava/nio/file/Path;[B[Ljava/nio/file/OpenOption;Ljava/lang/Object;)Ljava/nio/file/Path;",false));exportProfile++;
                    }else if(simple.equals("ShopeeAutomationUi")&&call.owner.equals("com/example/fxproject/ext/OtisTXLog")&&call.name.equals("writeString")&&call.desc.equals("(Ljava/nio/file/Path;Ljava/lang/CharSequence;[Ljava/nio/file/OpenOption;)Ljava/nio/file/Path;")){
                        method.instructions.set(call,new MethodInsnNode(Opcodes.INVOKESTATIC,helper,"append",call.desc,false));logWrite++;
                    }
                }
                ClassWriter writer=new ClassWriter(ClassWriter.COMPUTE_MAXS);cls.accept(writer);
                Path target=Paths.get(args[1]).resolve(name+".class");Files.createDirectories(target.getParent());Files.write(target,writer.toByteArray());
            }
        }
        if(loadProfile!=1||saveProfile!=1||exportProfile!=1||logWrite<1)throw new IllegalStateException("Profile IO hooks changed: "+Arrays.asList(loadProfile,saveProfile,exportProfile,logWrite));
        System.out.println("PASS async hooks: "+changed+"; refresh/card/drop/backup scan/archive/delete/rename and stream cleanup");
    }
}
