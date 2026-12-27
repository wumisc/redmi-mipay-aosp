package io.github.wumisc.xiaomiport;

import android.app.Activity;
import android.os.Bundle;
import android.widget.TextView;

/**
 * LSPosed 模块设置页（可选）：显示兼容模块状态与启用提示。
 */
public class SettingsActivity extends Activity {
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        TextView tv = new TextView(this);
        tv.setPadding(48, 96, 48, 48);
        tv.setTextSize(16f);
        tv.setText("小米服务栈 / 智能卡兼容模块 v0.8（Athens 致敬版 + 快捷刷卡）\n\n"
                + "请到 LSPosed 管理器中启用本模块，并勾选以下作用域：\n"
                + "com.xiaomi.account\n"
                + "com.miui.cloudservice\n"
                + "com.miui.tsmclient\n"
                + "com.mipay.wallet\n"
                + "com.miui.nextpay\n"
                + "com.miui.gallery\n"
                + "com.miui.newmidrive\n"
                + "com.android.systemui（双击小白条）\n"
                + "android / 系统框架（双击电源键、Home 键）\n\n"
                + "com.android.nfc 保持 AOSP 原样，无需勾选。\n"
                + "勾选新增作用域后重启生效。详细日志：adb logcat | grep XiaomiPort");
        setContentView(tv);
    }
}