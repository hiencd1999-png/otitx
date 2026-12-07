public final class VerifyView {
    public static void main(String[] args) throws Exception {
        Class<?> type = Class.forName("com.package.J", false, VerifyView.class.getClassLoader());
        if (type.getDeclaredMethods().length < 5) throw new AssertionError("Missing original methods");
        Class.forName("com.example.fxproject.ext.ViewProcess", true, VerifyView.class.getClassLoader());
        System.out.println("PASS: patched View classes loaded by JVM with full verification");
    }
}
