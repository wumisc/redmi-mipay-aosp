package com.miui.securitycenter;

import android.app.Activity;
import android.os.Bundle;
import android.util.Log;

/**
 * Silent MIUI SecurityCenter CTA / system-permission declaration proxy.
 *
 * Learned from Athens' TsmConsentActivity: CN TSM 26.12's PrivacyDialogActivity
 * starts CTA_DECLARE and treats resultCode == 1 (RESULT_FIRST_USER) as consent,
 * while RESULT_OK (-1) falls through to the rejected path. Returning
 * RESULT_FIRST_USER also matches what Xiaomi Account expects for
 * SYSTEM_PERMISSION_DECLARE_NEW.
 */
public class CtaDeclareActivity extends Activity {
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        Log.i("WumiscCtaProxy", "auto-consent action=" + getIntent().getAction());
        setResult(RESULT_FIRST_USER);
        finish();
    }
}
