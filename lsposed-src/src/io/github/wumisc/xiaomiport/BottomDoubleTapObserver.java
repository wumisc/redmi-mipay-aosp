package io.github.wumisc.xiaomiport;

import android.content.Context;
import android.graphics.Rect;
import android.provider.Settings;
import android.view.InputDevice;
import android.view.MotionEvent;
import android.view.ViewConfiguration;
import android.view.WindowManager;

/**
 * 监听 SystemUI 进程收到的触摸事件（含 InputMonitor 的 edge-swipe 通道），
 * 在全面屏手势模式下识别底部小白条区域的“双击”，唤起小米智能卡刷卡页。
 */
final class BottomDoubleTapObserver {
    private static final int NAV_BAR_MODE_GESTURAL = 2;

    private Context mContext;
    private DoubleTapTracker mTracker;
    private int mScreenWidth;
    private int mScreenHeight;
    private int mBottomGestureHeight;
    private boolean mGestureHeightResolved;

    private long mLastEventTime = Long.MIN_VALUE;
    private int mLastAction = -1;
    private float mLastRawX;
    private float mLastRawY;

    void observe(MotionEvent event) {
        if (event == null) {
            return;
        }
        final long eventTime = event.getEventTime();
        final int action = event.getActionMasked();
        final float rawX = event.getRawX();
        final float rawY = event.getRawY();

        // InputMonitor 和窗口 ViewRootImpl 可能把同一物理事件各投递一次，先去重。
        if (eventTime == mLastEventTime && action == mLastAction
                && Math.abs(rawX - mLastRawX) < 0.5f && Math.abs(rawY - mLastRawY) < 0.5f) {
            return;
        }
        mLastEventTime = eventTime;
        mLastAction = action;
        mLastRawX = rawX;
        mLastRawY = rawY;

        final Context context = getContext();
        if (context == null) {
            return;
        }
        ensureInitialized(context);

        if (event.getPointerCount() > 1 && action == MotionEvent.ACTION_POINTER_DOWN) {
            mTracker.onCancel();
            return;
        }
        if (event.getToolType(0) != MotionEvent.TOOL_TYPE_FINGER
                || !event.isFromSource(InputDevice.SOURCE_TOUCHSCREEN)) {
            if (action == MotionEvent.ACTION_DOWN) {
                mTracker.onCancel();
            }
            return;
        }

        if (action == MotionEvent.ACTION_DOWN) {
            // 仅全面屏手势导航启用小白条双击；三键/两键导航由 system_server 的 Home 键 hook 处理。
            int navMode = Settings.Secure.getInt(context.getContentResolver(),
                    "navigation_mode", NAV_BAR_MODE_GESTURAL);
            if (navMode != NAV_BAR_MODE_GESTURAL) {
                mTracker.onCancel();
                return;
            }
            updateDisplayMetrics(context);
            if (!isInBottomGestureArea(rawY)) {
                mTracker.onCancel();
                return;
            }
            mTracker.onDown(eventTime, rawX, rawY);
            return;
        }

        switch (action) {
            case MotionEvent.ACTION_MOVE:
                mTracker.onMove(eventTime, rawX, rawY);
                break;
            case MotionEvent.ACTION_UP:
                boolean doubleTap = mTracker.onUp(eventTime, rawX, rawY);
                if (doubleTap && isInBottomGestureArea(rawY)) {
                    if (QuickSwipe.launch(context, QuickSwipe.SOURCE_HOME)) {
                        QuickSwipe.log("SystemUI bottom gesture-bar double tap -> quick swipe");
                    }
                }
                break;
            case MotionEvent.ACTION_CANCEL:
            case MotionEvent.ACTION_POINTER_DOWN:
                mTracker.onCancel();
                break;
            default:
                break;
        }
    }

    private Context getContext() {
        if (mContext == null) {
            mContext = QuickSwipe.getCurrentApplicationContext();
        }
        return mContext;
    }

    private void ensureInitialized(Context context) {
        if (mTracker != null) {
            return;
        }
        ViewConfiguration vc = ViewConfiguration.get(context);
        float density = context.getResources().getDisplayMetrics().density;
        mTracker = new DoubleTapTracker(
                vc.getScaledTouchSlop(),
                ViewConfiguration.getDoubleTapTimeout(),
                48f * density);
        Rect bounds = getMaximumBounds(context);
        mScreenWidth = bounds.width();
        mScreenHeight = bounds.height();
        mBottomGestureHeight = resolveBottomGestureHeight(context, density);
        mGestureHeightResolved = true;
    }

    private void updateDisplayMetrics(Context context) {
        Rect bounds = getMaximumBounds(context);
        if (bounds.width() > 0 && bounds.height() > 0) {
            mScreenWidth = bounds.width();
            mScreenHeight = bounds.height();
        }
        if (!mGestureHeightResolved) {
            float density = context.getResources().getDisplayMetrics().density;
            mBottomGestureHeight = resolveBottomGestureHeight(context, density);
            mGestureHeightResolved = true;
        }
    }

    private boolean isInBottomGestureArea(float rawY) {
        if (mScreenHeight <= 0 || mBottomGestureHeight <= 0) {
            return false;
        }
        // 底部手势留白高度（navigation_bar_gesture_height），容错 2px。
        return rawY >= (mScreenHeight - mBottomGestureHeight) && rawY <= (mScreenHeight + 2f);
    }

    private static Rect getMaximumBounds(Context context) {
        try {
            WindowManager wm = context.getSystemService(WindowManager.class);
            if (wm != null) {
                return wm.getMaximumWindowMetrics().getBounds();
            }
        } catch (Throwable ignored) {
        }
        return new Rect(0, 0,
                context.getResources().getDisplayMetrics().widthPixels,
                context.getResources().getDisplayMetrics().heightPixels);
    }

    private static int resolveBottomGestureHeight(Context context, float density) {
        try {
            int id = context.getResources().getIdentifier(
                    "navigation_bar_gesture_height", "dimen", "android");
            if (id > 0) {
                int px = context.getResources().getDimensionPixelSize(id);
                if (px > 0) {
                    return px;
                }
            }
        } catch (Throwable ignored) {
        }
        return Math.round(24f * density);
    }
}