package io.github.wumisc.xiaomiport;

import java.lang.reflect.Field;
import java.util.Set;

import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XposedBridge;
import de.robv.android.xposed.XposedHelpers;

/**
 * 在目标 App 进程内应用 HyperOS 运行期身份：
 * 1. 反射修正 android.os.Build 的厂商/机型/版本字段（仅当前进程，不影响系统其他 App）；
 * 2. hook android.os.SystemProperties.get/getInt/getBoolean/getLong，返回 xaga 国行值，
 *    并对 ro.lineage.* / ro.modversion 等自定义 ROM 属性返回空串。
 *
 * 不修改 Build.VERSION.RELEASE / SDK_INT，避免 App 按 Android API 级别走错分支。
 */
final class HyperOsIdentity {
    private static final String TAG = "XiaomiPort";
    private static final String BUILD_CLASS = "android.os.Build";
    private static final String VERSION_CLASS = "android.os.Build$VERSION";

    private HyperOsIdentity() {
    }

    static boolean apply(String packageName) {
        String release = "17";
        try {
            if (android.os.Build.VERSION.RELEASE != null
                    && !android.os.Build.VERSION.RELEASE.isEmpty()) {
                release = android.os.Build.VERSION.RELEASE;
            }
        } catch (Throwable ignored) {
        }

        int fieldsOk = 0;
        int fieldsFailed = 0;
        fieldsOk += setField(BUILD_CLASS, "MANUFACTURER", HyperOsIdentityMap.MANUFACTURER) ? 1 : 0;
        fieldsOk += setField(BUILD_CLASS, "BRAND", HyperOsIdentityMap.BRAND) ? 1 : 0;
        fieldsOk += setField(BUILD_CLASS, "MODEL", HyperOsIdentityMap.MODEL) ? 1 : 0;
        fieldsOk += setField(BUILD_CLASS, "DEVICE", HyperOsIdentityMap.DEVICE) ? 1 : 0;
        fieldsOk += setField(BUILD_CLASS, "PRODUCT", HyperOsIdentityMap.DEVICE) ? 1 : 0;
        fieldsOk += setField(BUILD_CLASS, "BOARD", HyperOsIdentityMap.BOARD) ? 1 : 0;
        fieldsOk += setField(BUILD_CLASS, "DISPLAY", HyperOsIdentityMap.ROM_VERSION) ? 1 : 0;
        fieldsOk += setField(BUILD_CLASS, "ID", HyperOsIdentityMap.ROM_VERSION) ? 1 : 0;
        fieldsOk += setField(BUILD_CLASS, "FINGERPRINT",
                HyperOsIdentityMap.fingerprint(release, HyperOsIdentityMap.ROM_VERSION)) ? 1 : 0;
        fieldsOk += setField(BUILD_CLASS, "TAGS", "release-keys") ? 1 : 0;
        fieldsOk += setField(BUILD_CLASS, "TYPE", "user") ? 1 : 0;
        boolean versionOk = setField(VERSION_CLASS, "INCREMENTAL", HyperOsIdentityMap.ROM_VERSION);
        fieldsOk += versionOk ? 1 : 0;
        fieldsFailed = 12 - fieldsOk;

        int propHooks = hookSystemProperties(release);
        log("identity applied pkg=" + packageName + " fieldsOk=" + fieldsOk
                + " fieldsFailed=" + fieldsFailed + " propHookGroups=" + propHooks
                + " release=" + release);
        return fieldsOk > 0 || propHooks > 0;
    }

    private static boolean setField(String className, String fieldName, Object value) {
        try {
            Class<?> cls = Class.forName(className);
            Field field = cls.getDeclaredField(fieldName);
            field.setAccessible(true);
            field.set(null, value);
            return true;
        } catch (Throwable t) {
            return false;
        }
    }

    private static int hookSystemProperties(String release) {
        Class<?> sp = null;
        try {
            sp = Class.forName("android.os.SystemProperties");
        } catch (Throwable t) {
            sp = XposedHelpers.findClassIfExists("android.os.SystemProperties", null);
        }
        if (sp == null) {
            log("identity: android.os.SystemProperties not found");
            return 0;
        }
        int groups = 0;
        groups += hookStringGet(sp, release) ? 1 : 0;
        groups += hookTyped(sp, "getInt", "int", release) ? 1 : 0;
        groups += hookTyped(sp, "getLong", "long", release) ? 1 : 0;
        groups += hookTyped(sp, "getBoolean", "boolean", release) ? 1 : 0;
        return groups;
    }

    private static boolean hookStringGet(Class<?> sp, final String release) {
        try {
            Set<XC_MethodHook.Unhook> unhooks = XposedBridge.hookAllMethods(sp, "get",
                    new XC_MethodHook() {
                        @Override
                        protected void beforeHookedMethod(MethodHookParam param) {
                            if (param.args == null || param.args.length == 0
                                    || !(param.args[0] instanceof String)) {
                                return;
                            }
                            String key = (String) param.args[0];
                            String def = (param.args.length > 1 && param.args[1] instanceof String)
                                    ? (String) param.args[1] : "";
                            String mapped = HyperOsIdentityMap.map(key, def, release);
                            if (mapped != null) {
                                param.setResult(mapped);
                            }
                        }
                    });
            return unhooks != null && !unhooks.isEmpty();
        } catch (Throwable t) {
            log("identity hook SystemProperties.get failed: " + t);
            return false;
        }
    }

    private static boolean hookTyped(Class<?> sp, String method, final String returnType,
                                     final String release) {
        try {
            Set<XC_MethodHook.Unhook> unhooks = XposedBridge.hookAllMethods(sp, method,
                    new XC_MethodHook() {
                        @Override
                        protected void beforeHookedMethod(MethodHookParam param) {
                            if (param.args == null || param.args.length == 0
                                    || !(param.args[0] instanceof String)) {
                                return;
                            }
                            String key = (String) param.args[0];
                            String mapped = HyperOsIdentityMap.map(key, null, release);
                            if (mapped == null) {
                                return;
                            }
                            if ("boolean".equals(returnType)) {
                                param.setResult("1".equals(mapped) || "true".equalsIgnoreCase(mapped)
                                        || "yes".equalsIgnoreCase(mapped));
                            } else if ("long".equals(returnType)) {
                                try {
                                    param.setResult(Long.parseLong(mapped));
                                } catch (Throwable ignored) {
                                    param.setResult(0L);
                                }
                            } else {
                                try {
                                    param.setResult(Integer.parseInt(mapped));
                                } catch (Throwable ignored) {
                                    param.setResult(0);
                                }
                            }
                        }
                    });
            return unhooks != null && !unhooks.isEmpty();
        } catch (Throwable t) {
            log("identity hook SystemProperties." + method + " failed: " + t);
            return false;
        }
    }

    private static void log(String message) {
        XposedBridge.log(TAG + ": " + message);
    }
}
