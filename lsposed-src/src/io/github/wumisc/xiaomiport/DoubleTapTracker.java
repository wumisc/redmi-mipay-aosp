package io.github.wumisc.xiaomiport;

/**
 * 纯 Java 双击状态机，供 SystemUI 底部小白条双击唤起刷卡页使用。
 *
 * 不依赖 Android API，便于在云主机上做 JVM 单元测试；输入的时间/坐标来自 MotionEvent。
 * 规则：两次短按（按下到抬起不超过 doubleTapTimeout）、两次落点距离不超过 maxTapDistance、
 * 两次按下之间不超过 doubleTapTimeout，且两次都没有明显滑动，才算一次双击。
 */
final class DoubleTapTracker {

    private final int touchSlop;
    private final long doubleTapTimeout;
    private final float maxTapDistance;

    private boolean hasFirst;
    private boolean firstMoved;
    private long firstDownTime;
    private long firstUpTime;
    private float firstX;
    private float firstY;

    private boolean secondPending;
    private boolean secondMoved;
    private long secondDownTime;
    private float secondX;
    private float secondY;

    DoubleTapTracker(int touchSlop, long doubleTapTimeout, float maxTapDistance) {
        this.touchSlop = Math.max(1, touchSlop);
        this.doubleTapTimeout = Math.max(1L, doubleTapTimeout);
        this.maxTapDistance = Math.max(1f, maxTapDistance);
    }

    void reset() {
        hasFirst = false;
        firstMoved = false;
        firstDownTime = 0L;
        firstUpTime = 0L;
        firstX = 0f;
        firstY = 0f;
        secondPending = false;
        secondMoved = false;
        secondDownTime = 0L;
        secondX = 0f;
        secondY = 0f;
    }

    boolean onDown(long eventTime, float x, float y) {
        if (secondPending) {
            // 理论上两次按下之间必有一次抬起/取消；收到异常序列直接重置。
            reset();
        }
        if (hasFirst && !firstMoved && firstUpTime > 0L
                && eventTime >= firstUpTime
                && eventTime - firstUpTime <= doubleTapTimeout
                && distance(x, y, firstX, firstY) <= maxTapDistance) {
            secondPending = true;
            secondMoved = false;
            secondDownTime = eventTime;
            secondX = x;
            secondY = y;
            return false;
        }
        hasFirst = true;
        firstMoved = false;
        firstDownTime = eventTime;
        firstUpTime = 0L;
        firstX = x;
        firstY = y;
        return false;
    }

    boolean onMove(long eventTime, float x, float y) {
        if (secondPending) {
            if (distance(x, y, secondX, secondY) > touchSlop) {
                secondMoved = true;
            }
        } else if (hasFirst && !firstMoved) {
            if (distance(x, y, firstX, firstY) > touchSlop) {
                firstMoved = true;
            }
        }
        return false;
    }

    boolean onUp(long eventTime, float x, float y) {
        if (secondPending) {
            boolean ok = !secondMoved
                    && distance(x, y, secondX, secondY) <= touchSlop
                    && eventTime >= secondDownTime
                    && eventTime - secondDownTime <= doubleTapTimeout;
            reset();
            return ok;
        }
        if (hasFirst && !firstMoved
                && distance(x, y, firstX, firstY) <= touchSlop
                && eventTime >= firstDownTime
                && eventTime - firstDownTime <= doubleTapTimeout) {
            firstUpTime = eventTime;
            return false;
        }
        reset();
        return false;
    }

    void onCancel() {
        reset();
    }

    private static float distance(float x1, float y1, float x2, float y2) {
        float dx = x1 - x2;
        float dy = y1 - y2;
        return (float) Math.sqrt(dx * dx + dy * dy);
    }
}