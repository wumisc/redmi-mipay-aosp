package io.github.wumisc.xiaomiport;

import android.content.Context;
import android.content.Intent;
import android.os.Process;
import android.os.UserHandle;

import java.lang.reflect.Method;

import de.robv.android.xposed.XposedBridge;

/** 唤起国行小米智能卡快捷刷卡页（DoubleClickActivity）。 */
final class QuickSwipe {
    static final String SOURCE_POWER = "double_click_power";
    static final String SOURCE_HOME = "com_miui_home";

    private static final String TSM_PACKAGE = "com.miui.tsmclient";
    private static final String TSM_ACTIVITY = "com.miui.tsmclient.ui.quick.DoubleClickActivity";
    private static final String ACTION_DOUBLE_CLICK = "com.miui.intent.action.DOUBLE_CLICK";

    private QuickSwipe() {
    }

    static boolean launch(Context context, String source) {
        if (context == null) {
            log("QuickSwipe skip: null context, source=" + source);
            return false;
        }
        try {
            Intent intent = new Intent(ACTION_DOUBLE_CLICK);
            intent.setClassName(TSM_PACKAGE, TSM_ACTIVITY);
            intent.putExtra("event_source", source);
            intent.putExtra("auto_finish", true);
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK
                    | Intent.FLAG_ACTIVITY_SINGLE_TOP
                    | Intent.FLAG_ACTIVITY_CLEAR_TOP);
            boolean started = false;
            try {
                // Context.startActivityAsUser 是 @hide API，编译期用反射调用；失败再退回 startActivity。
                Method asUser = context.getClass().getMethod(
                        "startActivityAsUser", Intent.class, UserHandle.class);
                asUser.invoke(context, intent, Process.myUserHandle());
                started = true;
            } catch (Throwable asUserError) {
                log("QuickSwipe startActivityAsUser failed, retry startActivity: " + asUserError);
            }
            if (!started) {
                context.startActivity(intent);
            }
            log("QuickSwipe launched DoubleClickActivity, source=" + source);
            return true;
        } catch (Throwable t) {
            log("QuickSwipe launch failed, source=" + source + ": " + t);
            XposedBridge.log(t);
            return false;
        }
    }

    /**
     * SystemUI 的 InputEventReceiver 不在 View 树里，拿不到 View Context；
     * 通过 ActivityThread.currentApplication() 取 SystemUI Application Context。
     */
    static Context getCurrentApplicationContext() {
        try {
            Class<?> activityThread = Class.forName("android.app.ActivityThread");
            Method currentApplication = activityThread.getMethod("currentApplication");
            Object app = currentApplication.invoke(null);
            if (app instanceof Context) {
                return ((Context) app).getApplicationContext() != null
                        ? ((Context) app).getApplicationContext()
                        : (Context) app;
            }
        } catch (Throwable t) {
            log("QuickSwipe getCurrentApplicationContext failed: " + t);
        }
        return null;
    }

    static void log(String message) {
        XposedBridge.log("XiaomiPort: " + message);
    }
}