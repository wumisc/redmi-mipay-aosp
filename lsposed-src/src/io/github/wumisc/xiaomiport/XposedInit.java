package io.github.wumisc.xiaomiport;

import android.content.Context;
import android.provider.Settings;
import android.text.TextUtils;

import java.io.File;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import dalvik.system.PathClassLoader;
import de.robv.android.xposed.IXposedHookLoadPackage;
import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XC_MethodReplacement;
import de.robv.android.xposed.XposedBridge;
import de.robv.android.xposed.XposedHelpers;
import de.robv.android.xposed.callbacks.XC_LoadPackage;

/**
 * 类原生 Android 17 / LineageOS 24 小米账号 + 云服务 + 智能卡兼容入口（v0.6，xaga 通用）。
 *
 * 做三件事：
 * 1. 把 miui-compat-fix.jar（本模块自身，含 miui.os.Build 等 AOSP 兼容桩）以及
 *    miui-framework / miuix / micloud-sdk / com.xiaomi.nfc 作为父 ClassLoader 注入目标进程，
 *    解决 AOSP 17 缺少 MIUI 扩展类的问题；
 * 2. 修正 CN MITSMClient 26.12 的 DeviceInfoImpl（VAID / 机型）、
 *    CardInfo.getDeviceInfo 空实现，以及 VersionUtils (o4/t5.d) 的 ROM 类型 / 版本号；
 * 3. com.android.nfc 保持 AOSP 原样，不由 LSPosed 注入；NfcCompat 作为独立 priv-app 注册 mi_nfc。
 *
 * 类名按 CN MITSMClient 26.12 反编译结果编写，不照搬 POCO F5 的旧混淆名；
 * 所有 findClassIfExists / hook 都带异常保护，版本变化时不会让目标进程直接崩溃。
 */
public class XposedInit implements IXposedHookLoadPackage {

    private static final String TAG = "XiaomiPort";
    private static final String ROM_VERSION = "OS4.0.11.0.XHPCNXM";
    private static final String DEFAULT_DEVICE_MODEL = "xaga";

    private static final Set<String> TARGET_PACKAGES = new HashSet<>(Arrays.asList(
            "com.xiaomi.account",
            "com.miui.cloudservice",
            "com.miui.tsmclient",
            "com.mipay.wallet",
            "com.miui.nextpay",
            "com.miui.gallery",
            "com.miui.newmidrive"
    ));

    @Override
    public void handleLoadPackage(XC_LoadPackage.LoadPackageParam lpparam) throws Throwable {
        if (lpparam == null || lpparam.packageName == null) {
            return;
        }
        if (!TARGET_PACKAGES.contains(lpparam.packageName)) {
            return;
        }
        log("handleLoadPackage: " + lpparam.packageName + " process=" + lpparam.processName);
        injectCompatClassLoader(lpparam);

        try {
            if ("com.miui.tsmclient".equals(lpparam.packageName)) {
                hookTsmClient(lpparam);
            } else if ("com.mipay.wallet".equals(lpparam.packageName)) {
                hookWallet(lpparam);
            } else if ("com.xiaomi.account".equals(lpparam.packageName)
                    || "com.miui.cloudservice".equals(lpparam.packageName)) {
                hookXiaomiAccount(lpparam);
            }
        } catch (Throwable t) {
            log("hook " + lpparam.packageName + " failed: " + t);
            XposedBridge.log(t);
        }
    }

    // ---------------------------------------------------------------------
    // ClassLoader 注入
    // ---------------------------------------------------------------------

    private void injectCompatClassLoader(XC_LoadPackage.LoadPackageParam lpparam) {
        ClassLoader cl = lpparam.classLoader;
        if (cl == null) {
            return;
        }
        String compat = resolveCompatJar(cl);
        List<String> support = new ArrayList<>();
        addFrameworkJar(support, "miui-framework.jar");
        // v0.5: 不再把 miuix.jar 作为 parent 注入。miuix.jar 内置了带 0x66 资源常量的
        // androidx.startup 副本，会遮蔽目标 APK 自带的 0x7f 副本并导致启动崩溃；
        // 静态分析显示 CN 账号/云服务/相册/云盘/钱包/智能卡均不需要 miuix 独有类。
        addFrameworkJar(support, "micloud-sdk.jar");
        addFrameworkJar(support, "com.xiaomi.nfc.jar");
        addFrameworkJar(support, "com.nxp.nfc.jar");
        addExisting(support, "/system/framework/com.android.nfc_extras.jar");
        addExisting(support, "/system/framework/com.tms.nfc.jar");
        addExisting(support, "/system/framework/com.tms.cosdl.jar");

        if (compat == null && support.isEmpty()) {
            log("injectCompatClassLoader: no jars found for " + lpparam.packageName);
            return;
        }

        // 关键：小米账号 APK 自己就打包了 com.xiaomi.account.utils.MiuiIntent / MiuiSettings，
        // 仅替换 parent 无法遮住 APK 内同名类（类加载器会先查自己的 dexElements）。
        // 这里照 muyu Zygisk 的做法，把 compat dex element 前插到目标 ClassLoader 的
        // pathList.dexElements，确保兼容桩优先于 APK 自带的 MIUI 版本。
        boolean prepended = false;
        if (compat != null) {
            try {
                ClassLoader oldParent = cl.getParent();
                PathClassLoader compatLoader = new PathClassLoader(compat, oldParent);
                Object targetPathList = XposedHelpers.getObjectField(cl, "pathList");
                Object compatPathList = XposedHelpers.getObjectField(compatLoader, "pathList");
                Object[] targetElems = (Object[]) XposedHelpers.getObjectField(targetPathList, "dexElements");
                Object[] compatElems = (Object[]) XposedHelpers.getObjectField(compatPathList, "dexElements");
                if (targetElems != null && compatElems != null && compatElems.length > 0) {
                    Class<?> elemClass = compatElems[0].getClass();
                    Object[] merged = (Object[]) java.lang.reflect.Array.newInstance(
                            elemClass, compatElems.length + targetElems.length);
                    System.arraycopy(compatElems, 0, merged, 0, compatElems.length);
                    System.arraycopy(targetElems, 0, merged, compatElems.length, targetElems.length);
                    XposedHelpers.setObjectField(targetPathList, "dexElements", merged);
                    prepended = true;
                    log("prepend compat dex ok (" + lpparam.packageName + "): "
                            + compatElems.length + "+" + targetElems.length + " elems");
                }
            } catch (Throwable t) {
                log("prepend compat dex failed (" + lpparam.packageName + "): " + t);
            }
        }

        // 把 miui-framework / miuix / micloud-sdk / com.xiaomi.nfc 等作为 parent 提供。
        // 即使 prepend 成功，这些共享库仍走 parent；prepend 失败时把 compat 也塞进 parent 兜底。
        List<String> parentPaths = new ArrayList<>();
        if (!prepended && compat != null) {
            parentPaths.add(compat);
        }
        parentPaths.addAll(support);
        if (parentPaths.isEmpty()) {
            return;
        }
        String joined = TextUtils.join(":", parentPaths);
        try {
            ClassLoader oldParent = cl.getParent();
            PathClassLoader supportLoader = new PathClassLoader(joined, oldParent);
            XposedHelpers.setObjectField(cl, "parent", supportLoader);
            log("parent support ok (" + lpparam.packageName + "): " + joined);
        } catch (Throwable t) {
            log("parent inject failed (" + lpparam.packageName + "): " + t + ", fallback addDexPath");
            try {
                Object pathList = XposedHelpers.getObjectField(cl, "pathList");
                Method addDexPath = pathList.getClass().getMethod("addDexPath", String.class, File.class);
                addDexPath.invoke(pathList, joined, null);
                log("addDexPath fallback ok (" + lpparam.packageName + ")");
            } catch (Throwable t2) {
                log("addDexPath fallback failed (" + lpparam.packageName + "): " + t2);
                XposedBridge.log(t2);
            }
        }
    }

    private static String resolveCompatJar(ClassLoader cl) {
        String[] candidates = new String[]{
                "/system/framework/miui-compat-fix.jar",
                "/system_ext/framework/miui-compat-fix.jar",
                "/system/system_ext/framework/miui-compat-fix.jar"
        };
        for (String c : candidates) {
            if (new File(c).isFile()) {
                return c;
            }
        }
        String moduleApk = resolveModuleApk(cl);
        if (moduleApk != null) {
            log("compat jar missing, fallback module apk: " + moduleApk);
            return moduleApk;
        }
        return null;
    }

    private static String resolveModuleApk(ClassLoader cl) {
        // 先看当前 ClassLoader 的 dexElements 是否包含模块自身 APK
        try {
            Object pathList = XposedHelpers.getObjectField(cl, "pathList");
            Object[] elements = (Object[]) XposedHelpers.getObjectField(pathList, "dexElements");
            if (elements != null) {
                for (Object element : elements) {
                    Object path = XposedHelpers.getObjectField(element, "path");
                    if (path instanceof String && ((String) path).contains("io.github.wumisc.xiaomiport")) {
                        return (String) path;
                    }
                }
            }
        } catch (Throwable ignored) {
        }
        // 再扫描 /data/app 下的 base.apk
        try {
            File dataApp = new File("/data/app");
            File[] level1 = dataApp.listFiles();
            if (level1 != null) {
                for (File a : level1) {
                    File[] level2 = a.listFiles();
                    if (level2 == null) {
                        continue;
                    }
                    for (File b : level2) {
                        if (b.getName().contains("io.github.wumisc.xiaomiport")) {
                            File apk = new File(b, "base.apk");
                            if (apk.isFile()) {
                                return apk.getAbsolutePath();
                            }
                        }
                    }
                }
            }
        } catch (Throwable ignored) {
        }
        return null;
    }

    private static void addFrameworkJar(List<String> paths, String name) {
        String[] candidates = new String[]{
                "/system_ext/framework/" + name,
                "/system/system_ext/framework/" + name,
                "/system/framework/" + name
        };
        for (String c : candidates) {
            if (new File(c).isFile()) {
                if (!paths.contains(c)) {
                    paths.add(c);
                }
                return;
            }
        }
    }

    private static void addExisting(List<String> paths, String path) {
        if (new File(path).isFile() && !paths.contains(path)) {
            paths.add(path);
        }
    }

    // ---------------------------------------------------------------------
    // 小米智能卡 / MITSMClient
    // ---------------------------------------------------------------------

    private void hookTsmClient(XC_LoadPackage.LoadPackageParam lpparam) {
        ClassLoader cl = lpparam.classLoader;

        // DeviceInfoImpl: VAID 依赖小米 IdProvider，AOSP 缺失；机型按 mod_device（默认 xaga）。
        Class<?> deviceInfo = XposedHelpers.findClassIfExists(
                "com.miui.tsmclient.mitsmsdk.DeviceInfoImpl", cl);
        if (deviceInfo != null) {
            try {
                XposedBridge.hookAllMethods(deviceInfo, "getDeviceId", new XC_MethodHook() {
                    @Override
                    protected void afterHookedMethod(MethodHookParam param) {
                        Object result = param.getResult();
                        if (result instanceof String && !TextUtils.isEmpty((String) result)) {
                            return;
                        }
                        String androidId = null;
                        if (param.args != null && param.args.length > 0 && param.args[0] instanceof Context) {
                            try {
                                androidId = Settings.Secure.getString(
                                        ((Context) param.args[0]).getContentResolver(),
                                        Settings.Secure.ANDROID_ID);
                            } catch (Throwable ignored) {
                            }
                        }
                        if (TextUtils.isEmpty(androidId)) {
                            androidId = getDeviceModel();
                        }
                        param.setResult("vaid_" + androidId);
                        log("TSM DeviceInfoImpl.getDeviceId -> vaid_" + androidId);
                    }
                });
            } catch (Throwable t) {
                log("hook DeviceInfoImpl.getDeviceId failed: " + t);
            }
            try {
                XposedBridge.hookAllMethods(deviceInfo, "getDeviceModel", new XC_MethodHook() {
                    @Override
                    protected void afterHookedMethod(MethodHookParam param) {
                        // 类初始化时把 Build.PRODUCT 缓存在 PRODUCT_NAME；LOS 上是 lineage_xaga，
                        // 这里返回与国行系统一致的 mod_device（可用该属性覆盖）。
                        param.setResult(getDeviceModel());
                    }
                });
            } catch (Throwable t) {
                log("hook DeviceInfoImpl.getDeviceModel failed: " + t);
            }
        } else {
            log("DeviceInfoImpl not found");
        }

        // CardInfo.getDeviceInfo: 找不到 DeviceInfoImpl 时会落到匿名 CardInfo$2（全 null）。
        Class<?> cardInfo = XposedHelpers.findClassIfExists("com.miui.tsmclient.entity.CardInfo", cl);
        if (cardInfo != null) {
            try {
                XposedBridge.hookAllMethods(cardInfo, "getDeviceInfo", new XC_MethodHook() {
                    @Override
                    protected void afterHookedMethod(MethodHookParam param) {
                        Object result = param.getResult();
                        boolean dummy = result == null
                                || result.getClass().getName().startsWith("com.miui.tsmclient.entity.CardInfo$");
                        if (!dummy) {
                            return;
                        }
                        Class<?> dev = XposedHelpers.findClassIfExists(
                                "com.miui.tsmclient.mitsmsdk.DeviceInfoImpl", cl);
                        if (dev != null) {
                            try {
                                param.setResult(XposedHelpers.newInstance(dev));
                                log("CardInfo.getDeviceInfo replaced dummy with DeviceInfoImpl");
                            } catch (Throwable t) {
                                log("replace CardInfo.getDeviceInfo failed: " + t);
                            }
                        }
                    }
                });
            } catch (Throwable t) {
                log("hook CardInfo.getDeviceInfo failed: " + t);
            }
        }

        // 版本/ROM 类型：CN 26.12 的类仍在 com.miui.tsmclient.util.o4 与 t5.d。
        Class<?> versions = XposedHelpers.findClassIfExists("com.miui.tsmclient.util.o4", cl);
        hookConstant(versions, "d", "STABLE");
        hookConstant(versions, "f", "STABLE");
        hookConstant(versions, "g", ROM_VERSION);

        Class<?> propUtils = XposedHelpers.findClassIfExists("t5.d", cl);
        hookConstant(propUtils, "a", ROM_VERSION);
        hookConstant(propUtils, "b", Boolean.FALSE);
        hookConstant(propUtils, "c", Boolean.FALSE);
        hookConstant(propUtils, "d", Boolean.TRUE);

        // 记录关键类是否可加载，方便真机日志排查
        log("TSM class check: o4=" + (versions != null) + " t5.d=" + (propUtils != null));
    }

    private static String getDeviceModel() {
        try {
            Class<?> sp = Class.forName("android.os.SystemProperties");
            Object value = sp.getMethod("get", String.class, String.class)
                    .invoke(null, "ro.product.mod_device", DEFAULT_DEVICE_MODEL);
            if (value instanceof String && !TextUtils.isEmpty((String) value)) {
                return (String) value;
            }
        } catch (Throwable ignored) {
        }
        return DEFAULT_DEVICE_MODEL;
    }

    private static void hookConstant(Class<?> clazz, String method, Object value) {
        if (clazz == null) {
            return;
        }
        try {
            XposedBridge.hookAllMethods(clazz, method, new XC_MethodReplacement() {
                @Override
                protected Object replaceHookedMethod(MethodHookParam param) {
                    return value;
                }
            });
            log("hook constant " + clazz.getName() + "." + method + " -> " + value);
        } catch (Throwable t) {
            log("hook constant " + clazz.getName() + "." + method + " failed: " + t);
        }
    }

    // ---------------------------------------------------------------------
    // 小米钱包 / 账号 / 云服务 / NFC 服务
    // ---------------------------------------------------------------------

    private void hookWallet(XC_LoadPackage.LoadPackageParam lpparam) {
        // 钱包主体依赖 miui-framework / micloud-sdk / MiuiIntent 兼容类，已由 ClassLoader 注入提供。
        // 这里只做关键类探针，后续根据真机日志再补版本相关 hook。
        ClassLoader cl = lpparam.classLoader;
        log("wallet probe: miui.os.Build=" + classPresent(cl, "miui.os.Build")
                + " MiuiIntent=" + classPresent(cl, "com.xiaomi.account.utils.MiuiIntent")
                + " micloud-sdk=" + classPresent(cl, "com.xiaomi.account.utils.MiuiSettings"));
    }

    private void hookXiaomiAccount(XC_LoadPackage.LoadPackageParam lpparam) {
        ClassLoader cl = lpparam.classLoader;
        log("account probe: MiuiIntent=" + classPresent(cl, "com.xiaomi.account.utils.MiuiIntent")
                + " MiuiSettings=" + classPresent(cl, "com.xiaomi.account.utils.MiuiSettings")
                + " android.provider.MiuiSettings=" + classPresent(cl, "android.provider.MiuiSettings"));
        // 账号/云服务在 AOSP 17 上主要缺口是 MIUI 扩展类；由 ClassLoader 注入处理。
        // 如真机日志显示 MiuiIntent.getMiuiFlags 找不到，还可以在此 hook 调用方，但优先靠兼容类覆盖。
    }

    private static boolean classPresent(ClassLoader cl, String name) {
        try {
            Class.forName(name, false, cl);
            return true;
        } catch (Throwable t) {
            return false;
        }
    }

    private static void log(String message) {
        XposedBridge.log(TAG + ": " + message);
    }
}