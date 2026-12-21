package com.xiaomi.nfc;

// Transaction IDs are fixed by the stock HyperOS IMiNfcAdapter (AIDL adds
// FIRST_CALL_TRANSACTION): getSeRouting=1, getVersion=10, getFeatureVersion=11,
// activateSeInterface=22, deactivateSeInterface=23, stopPoll=24, startPoll=25.
// These match the full stock 29-method interface in com.xiaomi.nfc.jar.
interface IMiNfcAdapter {
    int getSeRouting() = 0;
    int getVersion() = 9;
    int getFeatureVersion(String feature) = 10;
    int activateSeInterface() = 21;
    int deactivateSeInterface() = 22;
    void stopPoll(int mode) = 23;
    void startPoll() = 24;
}
