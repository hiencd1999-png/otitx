package com.otistx.contacts;

import android.content.*;

/** Only shell/system callers holding android.permission.DUMP may invoke this component. */
public final class GenerateReceiver extends BroadcastReceiver {
    @Override public void onReceive(final Context context, final Intent intent) {
        final PendingResult pending = goAsync();
        new Thread(new Runnable() {
            @Override public void run() {
                try {
                    String result = ContactsRuntime.execute(context, intent.getStringExtra("action"), intent.getStringExtra("token"));
                    pending.setResultCode(-1);
                    pending.setResultData(result);
                } catch (Exception error) {
                    pending.setResultCode(1);
                    pending.setResultData("OTISTX_CONTACTS_ERROR " + error.getClass().getSimpleName() + ": " + error.getMessage());
                } finally { pending.finish(); }
            }
        }, "OtisTX-contacts").start();
    }
}
