package com.android.id.impl;

import android.content.Context;
import android.provider.Settings;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

/**
 * AOSP replacement for Xiaomi's com.android.id.impl.IdProviderImpl (VAID/OAID/UDID/AAID).
 * CN MITSMClient reflects this class to derive its "vaid_xxx" device id.
 */
public final class IdProviderImpl {
    public IdProviderImpl() {}

    public String getVAID(Context context) { return derive(context, "vaid:"); }
    public String getOAID(Context context) { return derive(context, "oaid:"); }
    public String getUDID(Context context) { return derive(context, "udid:"); }
    public String getAAID(Context context) { return derive(context, "aaid:"); }

    private static String derive(Context context, String prefix) {
        String seed = "";
        try {
            if (context != null) {
                seed = Settings.Secure.getString(context.getContentResolver(), Settings.Secure.ANDROID_ID);
            }
        } catch (Throwable ignored) {}
        if (seed == null || seed.isEmpty()) {
            seed = android.os.Build.FINGERPRINT + "|" + android.os.Build.DEVICE;
        }
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] hash = md.digest((prefix + seed).getBytes(StandardCharsets.UTF_8));
            StringBuilder sb = new StringBuilder(16);
            for (int i = 0; i < 8; i++) {
                sb.append(String.format("%02x", hash[i] & 0xff));
            }
            return sb.toString();
        } catch (Throwable t) {
            return "0123456789abcdef";
        }
    }
}
