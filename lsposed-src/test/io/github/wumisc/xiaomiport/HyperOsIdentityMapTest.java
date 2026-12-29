package io.github.wumisc.xiaomiport;

/** JVM 单元测试：HyperOS 运行期身份映射。 */
public final class HyperOsIdentityMapTest {
    private static int passed;

    public static void main(String[] args) {
        testMiuiProps();
        testBuildProps();
        testFingerprintAndDescription();
        testHiddenRomProps();
        testUnknownKey();
        System.out.println("HyperOsIdentityMapTest OK (" + passed + " cases)");
    }

    private static void testMiuiProps() {
        check("OS4".equals(HyperOsIdentityMap.map("ro.miui.ui.version.name", null, "17")),
                "miui version name");
        check("4".equals(HyperOsIdentityMap.map("ro.miui.ui.version.code", null, "17")),
                "miui version code");
        check("OS4.0.11.0.XHPCNXM".equals(
                HyperOsIdentityMap.map("ro.mi.os.version.name", null, "17")), "hyperos version");
        check("CN".equals(HyperOsIdentityMap.map("ro.miui.region", null, "17")), "region");
        check("xaga".equals(HyperOsIdentityMap.map("ro.product.mod_device", null, "17")),
                "mod device");
    }

    private static void testBuildProps() {
        check("Xiaomi".equals(HyperOsIdentityMap.map("ro.product.manufacturer", null, "17")),
                "manufacturer");
        check("Redmi".equals(HyperOsIdentityMap.map("ro.product.brand", null, "17")), "brand");
        check("22041216C".equals(HyperOsIdentityMap.map("ro.product.model", null, "17")), "model");
        check("xaga".equals(HyperOsIdentityMap.map("ro.product.device", null, "17")), "device");
        check("user".equals(HyperOsIdentityMap.map("ro.build.type", null, "17")), "build type");
        check("release-keys".equals(HyperOsIdentityMap.map("ro.build.tags", null, "17")), "tags");
        check("xaga".equals(HyperOsIdentityMap.map("ro.build.product", null, "17")), "build product");
    }

    private static void testFingerprintAndDescription() {
        String fp = HyperOsIdentityMap.map("ro.build.fingerprint", null, "17");
        check("Xiaomi/xaga/xaga:17/OS4.0.11.0.XHPCNXM/OS4.0.11.0.XHPCNXM:user/release-keys"
                .equals(fp), "fingerprint");
        check(!fp.contains("lineage"), "fingerprint hides lineage");
        String desc = HyperOsIdentityMap.map("ro.build.description", null, "17");
        check("xaga-user 17 OS4.0.11.0.XHPCNXM OS4.0.11.0.XHPCNXM release-keys".equals(desc),
                "description");
    }

    private static void testHiddenRomProps() {
        for (String key : new String[]{
                "ro.lineage.version", "ro.lineage.build.version", "ro.lineage.device",
                "ro.build.version.lineage", "ro.modversion", "ro.cm.version",
                "ro.infinity.version"}) {
            check("".equals(HyperOsIdentityMap.map(key, "lineage-24", "17")),
                    "hidden " + key);
            check(HyperOsIdentityMap.isHiddenRomProp(key), "hidden flag " + key);
        }
    }

    private static void testUnknownKey() {
        check(HyperOsIdentityMap.map("ro.something.else", "x", "17") == null, "unknown key");
        check(HyperOsIdentityMap.map(null, null, "17") == null, "null key");
        check(HyperOsIdentityMap.map("", null, "17") == null, "empty key");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError("FAILED: " + message);
        }
        passed++;
    }
}
