package io.github.wumisc.xiaomiport;

import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

/**
 * HyperOS 运行期身份映射（纯 Java，可 JVM 单测）。
 *
 * 只负责把少量检测点映射成 xaga 国行 HyperOS 的值，以及隐藏常见的 LineageOS/自定义
 * ROM 属性；不修改 Android 版本号和 SDK，避免 App 按 API 级别走错分支。
 */
final class HyperOsIdentityMap {
    static final String ROM_VERSION = "OS4.0.11.0.XHPCNXM";
    static final String DEVICE = "xaga";
    static final String MODEL = "22041216C";
    static final String MANUFACTURER = "Xiaomi";
    static final String BRAND = "Redmi";
    static final String BOARD = "mt6895";

    private static final Map<String, String> STATIC_PROPS;
    private static final Set<String> HIDDEN_ROM_PROPS;

    static {
        Map<String, String> m = new HashMap<>();
        // HyperOS 身份
        m.put("ro.mi.os.version.incremental", ROM_VERSION);
        m.put("ro.mi.os.version.name", ROM_VERSION);
        m.put("ro.mi.os.version.code", "4");
        m.put("ro.miui.ui.version.name", "OS4");
        m.put("ro.miui.ui.version.code", "4");
        m.put("ro.miui.region", "CN");
        m.put("ro.miui.cust_variant", "cn");
        m.put("ro.miui.build.region", "cn");
        m.put("ro.product.mod_device", DEVICE);
        // Build 字段对应的系统属性（供 App 直接 SystemProperties.get 时一致）
        m.put("ro.product.manufacturer", MANUFACTURER);
        m.put("ro.product.brand", BRAND);
        m.put("ro.product.model", MODEL);
        m.put("ro.product.device", DEVICE);
        m.put("ro.product.name", DEVICE);
        m.put("ro.product.board", BOARD);
        m.put("ro.build.display.id", ROM_VERSION);
        m.put("ro.build.id", ROM_VERSION);
        m.put("ro.build.version.incremental", ROM_VERSION);
        m.put("ro.build.type", "user");
        m.put("ro.build.tags", "release-keys");
        m.put("ro.build.flavor", DEVICE + "-user");
        m.put("ro.build.product", DEVICE);
        STATIC_PROPS = Collections.unmodifiableMap(m);

        Set<String> h = new HashSet<>();
        h.add("ro.lineage.version");
        h.add("ro.lineage.build.version");
        h.add("ro.lineage.device");
        h.add("ro.build.version.lineage");
        h.add("ro.modversion");
        h.add("ro.cm.version");
        h.add("ro.omni.version");
        h.add("ro.havoc.version");
        h.add("ro.infinity.version");
        HIDDEN_ROM_PROPS = Collections.unmodifiableSet(h);
    }

    private HyperOsIdentityMap() {
    }

    /**
     * @return 需要覆盖的新值；null 表示保持原值。
     */
    static String map(String key, String originalDefault, String release) {
        if (key == null || key.isEmpty()) {
            return null;
        }
        if (HIDDEN_ROM_PROPS.contains(key)) {
            return "";
        }
        if ("ro.build.description".equals(key)) {
            String rel = (release == null || release.isEmpty()) ? "17" : release;
            return DEVICE + "-user " + rel + " " + ROM_VERSION + " " + ROM_VERSION + " release-keys";
        }
        if ("ro.build.fingerprint".equals(key)) {
            return fingerprint(release, ROM_VERSION);
        }
        return STATIC_PROPS.get(key);
    }

    static String fingerprint(String release, String romVersion) {
        String rel = (release == null || release.isEmpty()) ? "17" : release;
        String ver = (romVersion == null || romVersion.isEmpty()) ? ROM_VERSION : romVersion;
        return MANUFACTURER + "/" + DEVICE + "/" + DEVICE + ":" + rel + "/" + ver + "/" + ver
                + ":user/release-keys";
    }

    static boolean isHiddenRomProp(String key) {
        return key != null && HIDDEN_ROM_PROPS.contains(key);
    }
}
