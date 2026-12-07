package com.otistx.contacts;

import android.content.*;
import android.database.Cursor;
import android.provider.ContactsContract;
import android.provider.ContactsContract.CommonDataKinds.*;
import java.io.*;
import java.nio.channels.*;
import java.security.SecureRandom;
import java.util.*;

/** Replace the Android address book with a new synthetic Vietnamese-format batch. */
public final class ContactsRuntime {
    static final String MIME = "vnd.android.cursor.item/vnd.otistx.synthetic-contact";
    static final String OWNER = "otistx-local-contacts-v2";
    static final String[] PREFIXES = {
        "032", "033", "034", "035", "036", "037", "038", "039", "086", "096", "097", "098",
        "070", "076", "077", "078", "079", "089", "090", "093",
        "081", "082", "083", "084", "085", "088", "091", "094"
    };
    static final SecureRandom RANDOM = new SecureRandom();
    static ContentResolver resolver;

    static List<Long> owned(String token) {
        List<Long> ids = new ArrayList<Long>();
        String where = "mimetype=? AND data1=?" + (token == null ? "" : " AND data2=?");
        String[] args = token == null ? new String[]{MIME, OWNER} : new String[]{MIME, OWNER, token};
        Cursor cursor = resolver.query(ContactsContract.Data.CONTENT_URI, new String[]{"raw_contact_id"}, where, args, null);
        if (cursor == null) throw new IllegalStateException("Contacts provider returned no cursor");
        try { while (cursor.moveToNext()) ids.add(cursor.getLong(0)); } finally { cursor.close(); }
        return ids;
    }

    static int rawCount() {
        Cursor cursor = resolver.query(ContactsContract.RawContacts.CONTENT_URI, new String[]{"_id"}, "deleted=0", null, null);
        if (cursor == null) throw new IllegalStateException("Contacts unavailable");
        try { return cursor.getCount(); } finally { cursor.close(); }
    }

    static String name(Set<String> used) {
        String[] family = {"Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Huỳnh", "Vũ", "Võ", "Đặng", "Bùi", "Đỗ", "Hồ", "Ngô", "Dương", "Đinh"};
        String[] middle = {"Minh", "Thanh", "Hoàng", "Gia", "Ngọc", "Quốc", "Bảo", "Đức", "Khánh", "Anh", "Thu", "Hải"};
        String[] given = {"An", "Bình", "Châu", "Dũng", "Giang", "Hà", "Hiếu", "Hùng", "Huy", "Khôi", "Lan", "Linh", "Long", "Mai", "Nam", "Ngân", "Như", "Phúc", "Quân", "Sơn", "Thảo", "Trang", "Trung", "Tuấn", "Vy"};
        String value;
        do { value = family[RANDOM.nextInt(family.length)] + " " + middle[RANDOM.nextInt(middle.length)] + " " + given[RANDOM.nextInt(given.length)]; }
        while (!used.add(value));
        return value;
    }

    /** Migrate only our legacy phone labels; preserve every contact and number. */
    static int normalizeLabels() throws Exception {
        ArrayList<ContentProviderOperation> ops = new ArrayList<ContentProviderOperation>();
        for (Long id : owned(null)) {
            ops.add(ContentProviderOperation.newUpdate(ContactsContract.Data.CONTENT_URI)
                    .withSelection("raw_contact_id=? AND mimetype=? AND data2=? AND data3=?",
                            new String[]{Long.toString(id), Phone.CONTENT_ITEM_TYPE,
                                    Integer.toString(Phone.TYPE_CUSTOM), "OtisTX giả lập"})
                    .withValue(Phone.TYPE, Phone.TYPE_MOBILE).withValue(Phone.LABEL, null).build());
        }
        if (ops.isEmpty()) return 0;
        int changed = 0;
        for (ContentProviderResult result : resolver.applyBatch(ContactsContract.AUTHORITY, ops))
            if (result.count != null) changed += result.count;
        return changed;
    }

    static String generate(String token) throws Exception {
        int previousTotal = rawCount();
        List<Long> previous = owned(null);
        List<Long> same = owned(token);
        if (!same.isEmpty()) {
            if (same.size() != previous.size() || same.size() != previousTotal || same.size() < 30 || same.size() > 50) throw new IllegalStateException("Incomplete existing batch");
            normalizeLabels();
            return "OTISTX_CONTACTS_OK token=" + token + " count=" + same.size() + " reused=true";
        }
        ArrayList<ContentProviderOperation> ops = new ArrayList<ContentProviderOperation>();
        ops.add(ContentProviderOperation.newDelete(ContactsContract.RawContacts.CONTENT_URI)
                .withSelection("deleted=0", null).withExpectedCount(previousTotal).build());
        int count = 30 + RANDOM.nextInt(21);
        Set<String> names = new HashSet<String>(), phones = new HashSet<String>();
        for (int i = 0; i < count; i++) {
            String phone;
            do { phone = PREFIXES[RANDOM.nextInt(PREFIXES.length)] + String.format(Locale.ROOT, "%07d", RANDOM.nextInt(10000000)); } while (!phones.add(phone));
            int raw = ops.size();
            ops.add(ContentProviderOperation.newInsert(ContactsContract.RawContacts.CONTENT_URI)
                    .withValue("account_type", null).withValue("account_name", null)
                    .withValue("aggregation_mode", ContactsContract.RawContacts.AGGREGATION_MODE_DISABLED).build());
            ops.add(ContentProviderOperation.newInsert(ContactsContract.Data.CONTENT_URI)
                    .withValueBackReference("raw_contact_id", raw).withValue("mimetype", StructuredName.CONTENT_ITEM_TYPE)
                    .withValue(StructuredName.DISPLAY_NAME, name(names)).build());
            ops.add(ContentProviderOperation.newInsert(ContactsContract.Data.CONTENT_URI)
                    .withValueBackReference("raw_contact_id", raw).withValue("mimetype", Phone.CONTENT_ITEM_TYPE)
                    .withValue(Phone.NUMBER, phone).withValue(Phone.TYPE, Phone.TYPE_MOBILE).build());
            ops.add(ContentProviderOperation.newInsert(ContactsContract.Data.CONTENT_URI)
                    .withValueBackReference("raw_contact_id", raw).withValue("mimetype", MIME)
                    .withValue("data1", OWNER).withValue("data2", token).build());
        }
        resolver.applyBatch(ContactsContract.AUTHORITY, ops);
        List<Long> current = owned(token);
        if (current.size() != count || owned(null).size() != count || rawCount() != count)
            throw new IllegalStateException("Contacts readback mismatch");
        return "OTISTX_CONTACTS_OK token=" + token + " count=" + count + " deleted=" + previousTotal + " resetAll=true";
    }

    public static synchronized String execute(Context context, String action, String token) throws Exception {
        resolver = context.getContentResolver();
        if ("inspect".equals(action)) return "OTISTX_CONTACTS_STATE owned=" + owned(null).size() + " total=" + rawCount();
        boolean normalize = "normalize-labels".equals(action);
        if (!normalize && (!"generate".equals(action) || token == null || !token.matches("[a-f0-9]{32}"))) throw new IllegalArgumentException("Invalid action/token");
        try (FileOutputStream file = new FileOutputStream(new File(context.getFilesDir(), "contacts.lock"), true);
             FileChannel channel = file.getChannel(); FileLock lock = channel.tryLock()) {
            if (lock == null) throw new IllegalStateException("Another contacts operation is active");
            if (normalize) return "OTISTX_CONTACTS_LABELS_OK updated=" + normalizeLabels();
            return generate(token);
        }
    }
}
