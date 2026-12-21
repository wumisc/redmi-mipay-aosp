package com.xiaomi.account.utils;

import java.lang.reflect.Method;
import miui.os.Build;

/** Preserves the Xiaomi Account metadata API on AOSP / LineageOS 24. */
public final class MiuiBuild {
    public static final boolean IS_TABLET = Build.IS_TABLET;
    public static final boolean IS_INTERNATIONAL_BUILD = Build.IS_INTERNATIONAL_BUILD;
    public static final boolean IS_PRIVATE_BUILD = Build.IS_PRIVATE_BUILD;
    public static final boolean IS_STABLE_VERSION = Build.IS_STABLE_VERSION;
    public static final boolean IS_ALPHA_BUILD = Build.IS_ALPHA_BUILD;
    public static final boolean IS_DEVELOPMENT_VERSION = Build.IS_DEVELOPMENT_VERSION;
    public static final boolean IS_DEBUGGABLE = Build.IS_DEBUGGABLE;

    private MiuiBuild() {}

    private static String prop(String key, String fallback) {
        try {
            Class<?> sp = Class.forName("android.os.SystemProperties");
            Method get = sp.getMethod("get", String.class, String.class);
            Object value = get.invoke(null, key, fallback);
            if (value instanceof String && !((String) value).isEmpty()) {
                return (String) value;
            }
        } catch (Throwable ignored) {}
        return fallback;
    }

    public static String getMiOSVersion() {
        return prop("ro.mi.os.version.name", "OS4.0.11.0.XHPCNXM");
    }

    public static String getMiuiVersion() {
        return prop("ro.miui.ui.version.name", "OS4");
    }

    public static int getMiuiVersionCode() {
        String v = prop("ro.miui.ui.version.code", "4");
        try {
            return Integer.parseInt(v);
        } catch (Throwable ignored) {
            return 4;
        }
    }

    public static String getRegion() {
        return Build.getRegion();
    }

    public static boolean isMiOSOrMiuiSystem() {
        return true;
    }

    public static boolean isPrivateWaterMarker() {
        return Build.IS_PRIVATE_WATER_MARKER;
    }

    public static boolean isRegion(String region) {
        return Build.checkRegion(region);
    }
}
