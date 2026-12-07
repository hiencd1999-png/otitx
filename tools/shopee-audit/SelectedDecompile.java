import jadx.api.*;
import java.io.File;
import java.nio.file.*;
import java.util.*;

/** Decompile only evidence-bearing classes; no app execution. */
public final class SelectedDecompile {
    public static void main(String[] argv) throws Exception {
        Set<String> selected=new HashSet<>(Files.readAllLines(Paths.get(argv[1])));
        JadxArgs args=new JadxArgs();
        args.setInputFile(new File(argv[0])); args.setSkipResources(true);
        args.setInlineMethods(false);args.setInlineAnonymousClasses(false);args.setMoveInnerClasses(false);
        args.setThreadsCount(2); args.setClassFilter(name->selected.contains(name));
        args.setOutDir(new File(argv[2]));
        try(JadxDecompiler jadx=new JadxDecompiler(args)) {
            jadx.load();
            int count=0;
            for(JavaClass cls:jadx.getClassesWithInners()) {
                String original=cls.getRawName(); if(!selected.contains(original))continue;
                Path target=Paths.get(argv[2]).resolve(original.replace('.', '/')+".java");
                Files.createDirectories(target.getParent());
                try {Files.writeString(target,cls.getCode());System.out.println("Saved "+original);count++;}
                catch(Exception failure){System.out.println("FAILED "+original+": "+failure);}
            }
            System.out.println("SAVED "+count+" of "+selected.size()+" requested classes");
        }
    }
}
