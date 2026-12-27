package io.github.wumisc.xiaomiport;

/** JVM 单元测试：直接编译运行，不依赖 Android。 */
public final class DoubleTapTrackerTest {
    private static int passed;

    public static void main(String[] args) {
        testQuickDoubleTap();
        testSlowSecondTap();
        testSlowFirstTap();
        testMovedFirstTap();
        testMovedSecondTap();
        testFastSwipeWithoutMoveEvents();
        testDifferentLocation();
        testCancelAndRetrigger();
        testSingleTapThenLongPause();
        System.out.println("DoubleTapTrackerTest OK (" + passed + " cases)");
    }

    private static DoubleTapTracker tracker() {
        return new DoubleTapTracker(20, 300L, 120f);
    }

    private static void testQuickDoubleTap() {
        DoubleTapTracker t = tracker();
        check(!t.onDown(1000, 500, 2400), "first down");
        check(!t.onUp(1050, 500, 2400), "first up");
        check(!t.onDown(1120, 502, 2400), "second down");
        check(t.onUp(1170, 502, 2400), "second up -> double tap");
    }

    private static void testSlowSecondTap() {
        DoubleTapTracker t = tracker();
        t.onDown(1000, 500, 2400);
        t.onUp(1050, 500, 2400);
        t.onDown(1400, 500, 2400); // 距上次抬起 350ms > 300ms
        check(!t.onUp(1450, 500, 2400), "slow second tap ignored");
    }

    private static void testSlowFirstTap() {
        DoubleTapTracker t = tracker();
        t.onDown(1000, 500, 2400);
        t.onUp(1350, 500, 2400); // 按下 350ms 才抬起（长按）
        t.onDown(1400, 500, 2400);
        check(!t.onUp(1450, 500, 2400), "long first tap ignored");
    }

    private static void testMovedFirstTap() {
        DoubleTapTracker t = tracker();
        t.onDown(1000, 500, 2400);
        t.onMove(1030, 530, 2400); // 滑动超过 20px
        t.onUp(1050, 530, 2400);
        t.onDown(1100, 500, 2400);
        check(!t.onUp(1150, 500, 2400), "moved first tap ignored");
    }

    private static void testMovedSecondTap() {
        DoubleTapTracker t = tracker();
        t.onDown(1000, 500, 2400);
        t.onUp(1050, 500, 2400);
        t.onDown(1100, 500, 2400);
        t.onMove(1130, 500, 2350); // 第二下变成滑动
        check(!t.onUp(1150, 500, 2350), "moved second tap ignored");
    }

    private static void testFastSwipeWithoutMoveEvents() {
        DoubleTapTracker t = tracker();
        // 第一下快速上滑（没有 MOVE 回调）：抬起位置远离按下位置，不能作为双击第一下
        t.onDown(1000, 500, 2400);
        t.onUp(1040, 500, 2300);
        t.onDown(1100, 500, 2400);
        check(!t.onUp(1140, 500, 2400), "first fast swipe without MOVE must not arm");

        // 第二下快速滑走：抬起位置远离第二下按点，也不能算双击
        t.onDown(2000, 500, 2400);
        t.onUp(2040, 500, 2400);
        t.onDown(2100, 500, 2400);
        check(!t.onUp(2140, 500, 2300), "second fast swipe without MOVE ignored");
    }

    private static void testDifferentLocation() {
        DoubleTapTracker t = tracker();
        t.onDown(1000, 500, 2400);
        t.onUp(1050, 500, 2400);
        t.onDown(1100, 700, 2400); // 距离 200px > 120px
        check(!t.onUp(1150, 700, 2400), "far second tap ignored");
    }

    private static void testCancelAndRetrigger() {
        DoubleTapTracker t = tracker();
        t.onDown(1000, 500, 2400);
        t.onUp(1050, 500, 2400);
        t.onCancel();
        t.onDown(1100, 500, 2400);
        check(!t.onUp(1150, 500, 2400), "cancel clears first tap");

        t.onDown(2000, 500, 2400);
        t.onUp(2050, 500, 2400);
        t.onDown(2100, 500, 2400);
        check(t.onUp(2150, 500, 2400), "new double tap works");
        t.onDown(2200, 500, 2400);
        t.onUp(2250, 500, 2400);
        t.onDown(2300, 500, 2400);
        check(t.onUp(2350, 500, 2400), "third tap starts fresh pair");
    }

    private static void testSingleTapThenLongPause() {
        DoubleTapTracker t = tracker();
        t.onDown(1000, 500, 2400);
        t.onUp(1050, 500, 2400);
        t.onMove(1300, 500, 2400);
        t.onDown(2000, 500, 2400);
        check(!t.onUp(2050, 500, 2400), "expired first tap cleared");
    }

    private static void check(boolean condition, String name) {
        if (!condition) {
            throw new AssertionError("FAILED: " + name);
        }
        passed++;
    }
}