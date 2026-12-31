package io.github.wumisc.xiaomiport;

import android.content.ComponentCallbacks;
import android.content.Context;
import android.content.res.Configuration;
import android.database.ContentObserver;
import android.graphics.Rect;
import android.os.Handler;
import android.os.HandlerThread;
import android.provider.Settings;
import android.view.InputDevice;
import android.view.MotionEvent;
import android.view.ViewConfiguration;
import android.view.WindowManager;

import java.util.concurrent.atomic.AtomicBoolean;

/**
 * 监听 SystemUI 进程收到的触摸事件（含 InputMonitor 的 edge-swipe 通道），
 * 在全面屏手势模式下识别底部小白条区域的“双击”，唤起小米智能卡刷卡页。
 *
 * v1.1.1 关键约束：dispatchInputEvent 在 SystemUI 主线程逐事件执行，绝不能在这里做
 * Binder / SettingsProvider / WindowManager 同步调用。导航模式、屏幕尺寸、手势条高度
 * 全部在独立 HandlerThread 异步初始化并缓存，配置/设置变化时再异步刷新；
 * 初始化完成前直接忽略触摸事件，保证输入热路径零 IPC。
 */
final class BottomDoubleTapObserver {
    private static final int NAV_BAR_MODE_GESTURAL = 2;
    private static final String KEY_NAVIGATION_MODE = "navigation_mode";
    private static final int NAV_MODE_RETRY_MAX = 12;
    private static final long NAV_MODE_RETRY_DELAY_MS = 5000L;

    private final AtomicBoolean mInitStarted = new AtomicBoolean(false);
    private volatile Context mAppContext;
    private volatile Handler mBgHandler;
    private volatile DoubleTapTracker mTracker;
    private volatile int mNavMode = -1;
    private volatile int mScreenHeight;
    private volatile int mBottomGestureHeight;
    private int mNavModeRetry;

    // 以下去重字段只在 SystemUI 主线程的 dispatchInputEvent 中访问
    private long mLastEventTime = Long.MIN_VALUE;
    private int mLastAction = -1;
    private float mLastRawX;
    private float mLastRawY;

    /**
     * 由 Application.onCreate hook 或首次触摸兜底调用；只启动后台线程，不阻塞调用线程。
     */
    void prime(Context context) {
        if (context == null) {
            return;
        }
        Context app = context.getApplicationContext();
        mAppContext = app != null ? app : context;
        if (!mInitStarted.compareAndSet(false, true)) {
            return;
        }
        try {
            HandlerThread thread = new HandlerThread("XiaomiPortQuickSwipe");
            thread.setDaemon(true);
            thread.start();
            Handler handler = new Handler(thread.getLooper());
            mBgHandler = handler;
            handler.post(new Runnable() {
                @Override
                public void run() {
                    initOnBackground();
                }
            });
        } catch (Throwable t) {
            mInitStarted.set(false);
            QuickSwipe.log("QuickSwipe observer init start failed: " + t);
        }
    }

    void observe(MotionEvent event) {
        if (event == null) {
            return;
        }
        final DoubleTapTracker tracker = mTracker;
        if (tracker == null) {
            // 正常情况下 Application.onCreate hook 已提前初始化；这里仅做一次无 IPC 的兜底。
            if (!mInitStarted.get()) {
                prime(QuickSwipe.getCurrentApplicationContext());
            }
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

        if (event.getPointerCount() > 1 && action == MotionEvent.ACTION_POINTER_DOWN) {
            tracker.onCancel();
            return;
        }
        if (event.getToolType(0) != MotionEvent.TOOL_TYPE_FINGER
                || !event.isFromSource(InputDevice.SOURCE_TOUCHSCREEN)) {
            if (action == MotionEvent.ACTION_DOWN) {
                tracker.onCancel();
            }
            return;
        }

        if (action == MotionEvent.ACTION_DOWN) {
            // 仅全面屏手势导航启用小白条双击；三键/两键导航由 system_server 的 Home 键 hook 处理。
            if (mNavMode != NAV_BAR_MODE_GESTURAL) {
                tracker.onCancel();
                return;
            }
            if (!isInBottomGestureArea(rawY)) {
                tracker.onCancel();
                return;
            }
            tracker.onDown(eventTime, rawX, rawY);
            return;
        }

        switch (action) {
            case MotionEvent.ACTION_MOVE:
                tracker.onMove(eventTime, rawX, rawY);
                break;
            case MotionEvent.ACTION_UP:
                boolean doubleTap = tracker.onUp(eventTime, rawX, rawY);
                if (doubleTap && mNavMode == NAV_BAR_MODE_GESTURAL
                        && isInBottomGestureArea(rawY)) {
                    Context context = mAppContext;
                    if (QuickSwipe.launch(context, QuickSwipe.SOURCE_HOME)) {
                        QuickSwipe.log("SystemUI bottom gesture-bar double tap -> quick swipe");
                    }
                }
                break;
            case MotionEvent.ACTION_CANCEL:
            case MotionEvent.ACTION_POINTER_DOWN:
                tracker.onCancel();
                break;
            default:
                break;
        }
    }

    private void initOnBackground() {
        final Context context = mAppContext;
        if (context == null) {
            return;
        }
        try {
            refreshNavMode(context);
            DoubleTapTracker tracker = buildTracker(context);
            refreshMetrics(context);
            try {
                context.getContentResolver().registerContentObserver(
                        Settings.Secure.getUriFor(KEY_NAVIGATION_MODE), false,
                        new ContentObserver(mBgHandler) {
                            @Override
                            public void onChange(boolean selfChange) {
                                refreshNavMode(context);
                            }
                        });
            } catch (Throwable t) {
                QuickSwipe.log("QuickSwipe navigation_mode observer failed: " + t);
            }
            try {
                context.registerComponentCallbacks(new ComponentCallbacks() {
                    @Override
                    public void onConfigurationChanged(Configuration newConfig) {
                        final Handler handler = mBgHandler;
                        if (handler != null) {
                            handler.post(new Runnable() {
                                @Override
                                public void run() {
                                    refreshMetrics(context);
                                }
                            });
                        }
                    }

                    @Override
                    public void onLowMemory() {
                    }
                });
            } catch (Throwable t) {
                QuickSwipe.log("QuickSwipe config callback failed: " + t);
            }
            mTracker = tracker;
        } catch (Throwable t) {
            QuickSwipe.log("QuickSwipe observer init failed: " + t);
        }
    }

    private void refreshNavMode(final Context context) {
        try {
            int mode = Settings.Secure.getInt(context.getContentResolver(),
                    KEY_NAVIGATION_MODE, NAV_BAR_MODE_GESTURAL);
            mNavMode = mode;
            mNavModeRetry = 0;
        } catch (Throwable t) {
            if (mNavModeRetry < NAV_MODE_RETRY_MAX) {
                mNavModeRetry++;
                final Handler handler = mBgHandler;
                if (handler != null) {
                    handler.postDelayed(new Runnable() {
                        @Override
                        public void run() {
                            refreshNavMode(context);
                        }
                    }, NAV_MODE_RETRY_DELAY_MS);
                }
            } else {
                QuickSwipe.log("QuickSwipe read navigation_mode failed: " + t);
            }
        }
    }

    private static DoubleTapTracker buildTracker(Context context) {
        ViewConfiguration vc = ViewConfiguration.get(context);
        float density = context.getResources().getDisplayMetrics().density;
        return new DoubleTapTracker(
                vc.getScaledTouchSlop(),
                ViewConfiguration.getDoubleTapTimeout(),
                48f * density);
    }

    private void refreshMetrics(Context context) {
        try {
            float density = context.getResources().getDisplayMetrics().density;
            Rect bounds = getMaximumBounds(context);
            if (bounds.height() > 0) {
                mScreenHeight = bounds.height();
            }
            int gestureHeight = resolveBottomGestureHeight(context, density);
            if (gestureHeight > 0) {
                mBottomGestureHeight = gestureHeight;
            }
        } catch (Throwable t) {
            QuickSwipe.log("QuickSwipe refresh metrics failed: " + t);
        }
    }

    private boolean isInBottomGestureArea(float rawY) {
        int screenHeight = mScreenHeight;
        int gestureHeight = mBottomGestureHeight;
        if (screenHeight <= 0 || gestureHeight <= 0) {
            return false;
        }
        // 底部手势留白高度（navigation_bar_gesture_height），容错 2px。
        return rawY >= (screenHeight - gestureHeight) && rawY <= (screenHeight + 2f);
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
