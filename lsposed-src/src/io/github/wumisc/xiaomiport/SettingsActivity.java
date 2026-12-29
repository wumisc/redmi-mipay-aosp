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
        tv.setText("小米服务栈 / HyperOS 兼容模块 v1.1\n\n"
                + "小米服务全栈（请勾选）：\n"
                + "com.xiaomi.account\n"
                + "com.miui.cloudservice\n"
                + "com.miui.tsmclient\n"
                + "com.mipay.wallet\n"
                + "com.miui.nextpay\n"
                + "com.miui.gallery\n"
                + "com.miui.newmidrive\n"
                + "com.android.systemui（双击小白条）\n"
                + "android / 系统框架（双击电源键、Home 键）\n\n"
                + "其他国产 App 的 HyperOS 兼容 profile：\n"
                + "在 LSPosed 管理器里把该 App 也加入本模块作用域并重启即可。\n"
                + "普通作用域 App 会在进程内伪装 Build 字段与 SystemProperties（xaga / HyperOS OS4），\n"
                + "隐藏 LineageOS 属性，并只注入 MIUI 兼容桩类（miui.os.Build、MiuiSettings 等）；\n"
                + "不会注入小米完整支持库，也不会执行智能卡/账号专有 hook。\n\n"
                + "com.android.nfc 保持 AOSP 原样，无需勾选。\n"
                + "详细日志：adb logcat | grep XiaomiPort");
        setContentView(tv);
    }
}