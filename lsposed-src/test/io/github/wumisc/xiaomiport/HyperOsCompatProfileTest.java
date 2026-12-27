package io.github.wumisc.xiaomiport;

/** JVM 单元测试：HyperOS 按应用 profile 判定，不依赖 Android。 */
public final class HyperOsCompatProfileTest {
    private static int passed;

    public static void main(String[] args) {
        testFullStackPackages();
        testShimOnlyScopedApps();
        testSystemHooks();
        testNfcSkipped();
        testNullOrEmpty();
        testShouldInject();
        System.out.println("HyperOsCompatProfileTest OK (" + passed + " cases)");
    }

    private static void testFullStackPackages() {
        for (String pkg : new String[]{
                "com.xiaomi.account",
                "com.miui.cloudservice",
                "com.miui.tsmclient",
                "com.mipay.wallet",
                "com.miui.nextpay",
                "com.miui.gallery",
                "com.miui.newmidrive"}) {
            check(HyperOsCompatProfile.FULL_STACK.equals(
                    HyperOsCompatProfile.classify(pkg)), "full-stack " + pkg);
            check(HyperOsCompatProfile.isFullStack(pkg), "isFullStack " + pkg);
        }
    }

    private static void testShimOnlyScopedApps() {
        for (String pkg : new String[]{
                "com.tencent.mm",
                "com.eg.android.AlipayGphone",
                "com.taobao.taobao",
                "com.xingin.xhs",
                "com.sankuai.meituan"}) {
            check(HyperOsCompatProfile.SHIM_ONLY.equals(
                    HyperOsCompatProfile.classify(pkg)), "shim-only " + pkg);
            check(!HyperOsCompatProfile.isFullStack(pkg), "not full stack " + pkg);
        }
    }

    private static void testSystemHooks() {
        check(HyperOsCompatProfile.SYSTEM_HOOK.equals(
                HyperOsCompatProfile.classify("android")), "android system-hook");
        check(HyperOsCompatProfile.SYSTEM_HOOK.equals(
                HyperOsCompatProfile.classify("com.android.systemui")), "systemui system-hook");
    }

    private static void testNfcSkipped() {
        check(HyperOsCompatProfile.SKIP.equals(
                HyperOsCompatProfile.classify("com.android.nfc")), "nfc skipped");
    }

    private static void testNullOrEmpty() {
        check(HyperOsCompatProfile.SKIP.equals(
                HyperOsCompatProfile.classify(null)), "null skipped");
        check(HyperOsCompatProfile.SKIP.equals(
                HyperOsCompatProfile.classify("")), "empty skipped");
    }

    private static void testShouldInject() {
        check(HyperOsCompatProfile.shouldInjectCompatDex("com.miui.gallery"), "gallery injects");
        check(HyperOsCompatProfile.shouldInjectCompatDex("com.tencent.mm"), "scoped app injects");
        check(!HyperOsCompatProfile.shouldInjectCompatDex("android"), "android no compat dex");
        check(!HyperOsCompatProfile.shouldInjectCompatDex("com.android.systemui"),
                "systemui no compat dex");
        check(!HyperOsCompatProfile.shouldInjectCompatDex("com.android.nfc"), "nfc no compat dex");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError("FAILED: " + message);
        }
        passed++;
    }
}