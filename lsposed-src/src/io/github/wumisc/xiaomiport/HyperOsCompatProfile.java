package io.github.wumisc.xiaomiport;

import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;

/**
 * 按包名选择 HyperOS 兼容 profile。
 *
 * LSPosed 只会把模块加载到用户勾选的作用域 App，因此这里把“LSPosed 作用域”本身
 * 当作按应用开关：
 * - 小米服务全栈包：注入完整 miui-framework / micloud-sdk / NFC 支持库，并执行小米专有 hook；
 * - 普通作用域 App：只前插 miui-compat-fix 的兼容桩类（miui.os.Build、MiuiSettings 等），
 *   让已经全局看到 HyperOS 属性的 App 不再因缺少 MIUI 类而崩溃；不注入小米完整支持库，
 *   也不执行智能卡/账号等专有 hook；
 * - android / com.android.systemui：只执行快捷刷卡系统 hook，不注入兼容 dex；
 * - com.android.nfc：保持 AOSP 原样，明确跳过。
 */
final class HyperOsCompatProfile {

    static final String FULL_STACK = "full-stack";
    static final String SHIM_ONLY = "shim-only";
    static final String SYSTEM_HOOK = "system-hook";
    static final String SKIP = "skip";

    private static final Set<String> FULL_STACK_PACKAGES = Collections.unmodifiableSet(
            new HashSet<>(Arrays.asList(
                    "com.xiaomi.account",
                    "com.miui.cloudservice",
                    "com.miui.tsmclient",
                    "com.mipay.wallet",
                    "com.miui.nextpay",
                    "com.miui.gallery",
                    "com.miui.newmidrive"
            )));

    private HyperOsCompatProfile() {
    }

    static String classify(String packageName) {
        if (packageName == null || packageName.isEmpty()) {
            return SKIP;
        }
        if ("android".equals(packageName) || "com.android.systemui".equals(packageName)) {
            return SYSTEM_HOOK;
        }
        if ("com.android.nfc".equals(packageName)) {
            return SKIP;
        }
        if (FULL_STACK_PACKAGES.contains(packageName)) {
            return FULL_STACK;
        }
        // LSPosed 作用域是用户显式勾选的，因此其余作用域包按“仅兼容桩”处理。
        return SHIM_ONLY;
    }

    static boolean isFullStack(String packageName) {
        return FULL_STACK_PACKAGES.contains(packageName);
    }

    static boolean shouldInjectCompatDex(String packageName) {
        String profile = classify(packageName);
        return FULL_STACK.equals(profile) || SHIM_ONLY.equals(profile);
    }
}