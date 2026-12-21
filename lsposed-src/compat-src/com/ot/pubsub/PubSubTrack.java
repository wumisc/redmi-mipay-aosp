package com.ot.pubsub;

import android.content.Context;
import java.util.Map;

/** No-op OneTrack PubSub tracker so Xiaomi Account starts without Xiaomi's analytics SDK. */
public final class PubSubTrack {
    private PubSubTrack() {}

    public static PubSubTrack createInstance(Context context, Configuration configuration) {
        return new PubSubTrack();
    }

    public static void setAccessNetworkEnable(Context context, boolean enabled) {}

    public void setCommonProperty(Map<String, String> properties) {}

    public void track(String event, String label, Map<String, String> properties) {}
}
