package android.nfc;

/** Compile-only stub for LineageOS 24 / Android 17 NfcOemExtension. */
public final class NfcOemExtension {
    public static final int POLLING_STATE_CHANGE_SUCCEEDED = 1;
    public RoutingStatus getRoutingStatus() { return null; }
    public long getMaxPausePollingTimeoutMills() { return 0; }
    public int pausePolling(long timeoutInMs) { return 0; }
    public int resumePolling() { return 0; }
}
