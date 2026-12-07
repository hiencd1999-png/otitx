package com.example.fxproject.ext;

import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.Locale;

/** A single user-entered deep link, opened only on the selected device. */
public final class ShopeeLink {
    private ShopeeLink() {}
    public static String validate(String input) {
        String value = input == null ? "" : input.trim();
        if (value.isEmpty()) throw new IllegalArgumentException("Nhập một link Shopee vào ô bên dưới thông tin thiết bị.");
        if (value.length() > 4096 || value.chars().anyMatch(c -> Character.isWhitespace(c) || Character.isISOControl(c)))
            throw new IllegalArgumentException("Chỉ nhập một link Shopee, không có khoảng trắng hoặc xuống dòng.");
        URI uri;
        try { uri = URI.create(value); }
        catch (IllegalArgumentException error) { throw new IllegalArgumentException("Link Shopee không hợp lệ."); }
        String host = uri.getHost() == null ? "" : uri.getHost().toLowerCase(Locale.ROOT);
        boolean shopee = host.equals("shopee.vn") || host.endsWith(".shopee.vn")
                || host.equals("shp.ee") || host.endsWith(".shp.ee")
                || host.equals("shope.ee") || host.endsWith(".shope.ee");
        if (!("https".equalsIgnoreCase(uri.getScheme()) || "http".equalsIgnoreCase(uri.getScheme()))
                || !shopee || uri.getRawUserInfo() != null)
            throw new IllegalArgumentException("Dùng link https://shopee.vn, s.shopee.vn hoặc link rút gọn Shopee.");
        return value;
    }
    private static Path file(Path root) { return root.resolve("data/extended/shopee-link.txt"); }
    public static String load(Path root) throws IOException {
        Path file = file(root);
        if (!Files.exists(file)) return "";
        if (Files.size(file) > 16384) throw new IOException("File link Shopee quá lớn.");
        return Files.readString(file, StandardCharsets.UTF_8).trim();
    }
    public static void save(Path root, String text) throws IOException {
        String value = text == null || text.trim().isEmpty() ? "" : validate(text);
        Path target = file(root);
        Files.createDirectories(target.getParent());
        Path staged = Files.createTempFile(target.getParent(), "shopee-link-", ".tmp");
        try {
            Files.writeString(staged, value, StandardCharsets.UTF_8);
            try { Files.move(staged, target, StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE); }
            catch (AtomicMoveNotSupportedException error) { Files.move(staged, target, StandardCopyOption.REPLACE_EXISTING); }
        } finally { Files.deleteIfExists(staged); }
    }
    public static String command(String url) {
        return "am start -a android.intent.action.VIEW -p com.shopee.vn -d " + DeviceWifi.quote(validate(url));
    }
    public static void open(AdbWifiConnection connection, String key, String serial, String url) throws Exception {
        String command = command(url);
        AdbWifiConnection.Session session = connection.openForKey(key, serial);
        if (!session.shell("getprop ro.twrp.version").trim().isEmpty()
                || !"1".equals(session.shell("getprop sys.boot_completed").trim()))
            throw new IOException("Chờ điện thoại khởi động xong Android rồi bấm Shopee.");
        String output = session.shell(command);
        String lower = output.toLowerCase(Locale.ROOT);
        if (lower.contains("error:") || lower.contains("exception") || lower.contains("permission denial")
                || lower.contains("unable to resolve intent"))
            throw new IOException("Không mở được link trong Shopee. Kiểm tra app com.shopee.vn đã cài. " + output.trim());
    }
}
