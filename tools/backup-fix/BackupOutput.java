package com.example.fxproject.ext;

import java.io.IOException;
import java.util.regex.Pattern;

/** Command-specific handling for TWRP's optional partition warning. */
public final class BackupOutput {
    private static final Pattern DATA_ONLY = Pattern.compile("twrp[ \\t]+backup[ \\t]+D(?:[ \\t]+[A-Za-z0-9_.-]+)?");
    private static final Pattern COMPLETED = Pattern.compile("(?m)^\\[BACKUP COMPLETED IN [0-9]+ SECONDS\\]\\r?$");
    private static final Pattern PRELOAD = Pattern.compile("(?m)^Failed to mount '/preload' \\(Invalid argument\\)\\r?$");

    private BackupOutput() {}

    public static String verifiedOutput(String output, String token, String command) throws IOException {
        if (command != null && DATA_ONLY.matcher(command.trim()).matches() && output != null) {
            // A success token must occupy its own line, as emitted by CheckedShell.
            if (token == null || token.isEmpty() || !Pattern.compile("(?m)^" + Pattern.quote(token) + "\\r?$").matcher(output).find()
                    || !COMPLETED.matcher(output).find()) {
                throw new IOException("TWRP chưa xác nhận backup Data hoàn tất và lệnh thành công.");
            }
            // Validate everything else using the existing strict checker. Keep the
            // original warning in the returned output and in the automation log.
            RestoreFlow.verifiedOutput(PRELOAD.matcher(output).replaceAll(""), token);
            return output.replace(token, "").trim();
        }
        return RestoreFlow.verifiedOutput(output, token);
    }
}
