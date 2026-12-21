package android.nfc;

import android.content.Context;

/** Compile-only stub for the hidden AOSP NFC APIs used by NfcCompat. */
public final class NfcAdapter {
    public static NfcAdapter getDefaultAdapter(Context context) { return null; }
    public boolean isEnabled() { return false; }
    public NfcOemExtension getNfcOemExtension() { return null; }
}
