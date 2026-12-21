package miui.cloud;

import android.content.Context;

/** Compatibility stub for CN Xiaomi Cloud 1.12.0.10.70 SNS token path on AOSP. */
public final class XiaomiAccountManager {
    private XiaomiAccountManager() {}

    public static String getSnsAccessToken(Context context, String snsType) {
        return null;
    }
}
