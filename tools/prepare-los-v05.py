#!/usr/bin/env python3
"""构建 v0.5「全栈国内版小米服务 + 智能卡 + 云盘/相册」LineageOS 24 模块资产（幂等可重跑）。

与 v0.3 的关键差异：
1. 不再把 AOSP NfcNci 当成 testkey 阵营：LOS 24 的 NfcNciApex 由 Lineage 的 nfc 证书签名，
   且 com.android.nfc / com.miui.tsmclient 共用 android.uid.nfc。因此本模块把
   NQNfcNci、MITSMClient、MIpay、MINextpay 以及 Xiaomi Account / Cloud 统一用
   Lineage 的 nfc 证书重签，sehcon 映射到 nfc 域（user=nfc seinfo=nfc -> domain=nfc）。
2. 新增 LSPosed 兼容模块（io.github.wumisc.xiaomiport）：把本模块自带的 miui-compat-fix.jar
   （含 miui.os.Build 等 AOSP 桩）以及 miui-framework/miuix/micloud-sdk/com.xiaomi.nfc
   作为父 ClassLoader 注入目标进程，并针对 warsaw MITSMClient 26.10.09.4.f 做版本/设备信息 hook。
3. 合并 muyu 的官方 Xiaomi Account + Cloud 资产与 micloud-sdk.jar，支持登录小米账号与云服务。
4. 提取 NQNfcNci 自带的 NXP SN100 native 库，供 APEX 内替换或 system_ext 场景使用。
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "module"
STAGING = ROOT / "staging/module/system"
MUYU = ROOT / "refs/muyu_xiaomi_account"
CN = ROOT / "refs/cn_stack"
LSPOSED_SRC = ROOT / "lsposed-src"
BUILD = ROOT / "build/lsposed"
LINEAGE_BUILD = ROOT / "refs/lineage_build/target/product/security"
KEY = LINEAGE_BUILD / "nfc.pk8"
CERT = LINEAGE_BUILD / "nfc.x509.pem"
ANDROID_JAR = Path("/home/user/tools/android-sdk/platforms/android-37.0/android.jar")
BUILD_TOOLS = Path("/home/user/tools/android-sdk/build-tools/37.0.0")
APKSIGNER = BUILD_TOOLS / "apksigner"
AAPT2 = BUILD_TOOLS / "aapt2"
D8 = BUILD_TOOLS / "d8"
ZIPALIGN = BUILD_TOOLS / "zipalign"
JAVAC = Path("/home/user/tools/jdk/bin/javac")
KEYTOOL = Path("/home/user/tools/jdk/bin/keytool")

# v0.5 国内版全栈资产（CN OTA / 用户提供 / 国内应用源），所有非钱包组件统一重签 nfc 证书，
# 保持与已安装的 v0.4.x 模块包（同为 nfc 证书）签名一致，避免系统应用升级签名冲突。
NFC_RESIGN_APKS = {
    "system/system_ext/priv-app/NQNfcNci/NQNfcNci.apk":
        STAGING / "product/pangu/system/app/NQNfcNci/NQNfcNci.apk",
    "system/system_ext/priv-app/MITSMClient/MITSMClient.apk":
        CN / "MITSMClient-26.12.15.403.f.apk",
    "system/system_ext/priv-app/MIUIXiaomiAccount/MIUIXiaomiAccount.apk":
        CN / "XiaomiAccount-R-26.01.30.00-87g.apk",
    "system/system_ext/priv-app/MIUICloudService/MIUICloudService.apk":
        CN / "CloudService-1.12.0.10.70-cn.apk",
    "system/system_ext/priv-app/MiuiGallery/MiuiGallery.apk":
        CN / "MiuiGallery-4.3.1.21-cn.apk",
    "system/system_ext/app/MiDrive/MiDrive.apk":
        CN / "MiDrive-1.12.0.9.12-cn.apk",
}
# 钱包本体与 Nextpay 保留小米原签名（MIpay 启动校验小米证书 MD5；CN 钱包/Nextpay 均为小米原签）。
STOCK_UNMODIFIED_APKS = {
    "system/system_ext/app/MINextpay/MINextpay.apk":
        CN / "MINextpay-26.12.10.403.apk",
    "system/system_ext/app/MIpay/MIpay.apk":
        CN / "MIpay-6.117.0.5812.2761.apk",
}
# 旧 muyu Global 账号/云服务目录（模块升级时必须删除，避免与 CN 版重复包名）
OLD_DIRS = [
    MOD / "system/system_ext/priv-app/MIUIXiaomiAccountGlobal",
    MOD / "system/system_ext/priv-app/MIUICloudServiceGlobal",
]
PRIVAPP_PACKAGES = {
    "com.xiaomi.account": ("system/system_ext/priv-app/MIUIXiaomiAccount/MIUIXiaomiAccount.apk", "privapp-permissions-com.xiaomi.account.xml"),
    "com.miui.cloudservice": ("system/system_ext/priv-app/MIUICloudService/MIUICloudService.apk", "privapp-permissions-com.miui.cloudservice.xml"),
    "com.miui.tsmclient": ("system/system_ext/priv-app/MITSMClient/MITSMClient.apk", "privapp-permissions-mitsmclient.xml"),
    "com.miui.gallery": ("system/system_ext/priv-app/MiuiGallery/MiuiGallery.apk", "privapp-permissions-com.miui.gallery.xml"),
    "com.miui.newmidrive": ("system/system_ext/app/MiDrive/MiDrive.apk", "privapp-permissions-com.miui.newmidrive.xml"),
}
# 非 APEX 场景下 NQNfcNci 作为 system_ext 普通权限应用时，从 /system_ext/lib64 查找的库；
# 只挑 MIUI/高通 NXP 专有、AOSP 基础系统里不存在的名字，避免覆盖 libc++/libbinder 等。
EXTRA_LIB_NAMES = {
    "libsn100nfc_nci_jni.so",
    "libsn100nfc-nci.so",
    "libnqnfc_nci_jni.so",
    "libstatslog_nfc.so",
    "libchrome.so",
    "libclang_rt.ubsan_standalone-aarch64-android.so",
    "libutilscallstack.so",
    "libmemunreachable.so",
    "libunwindstack.so",
    "libevent.so",
    "libapexsupport.so",
    "libaconfig_storage_read_api_cc.so",
    "liblzma.so",
    "server_configurable_flags.so",
    "android.hardware.nfc@1.0.so",
    "android.hardware.nfc@1.1.so",
    "android.hardware.nfc@1.2.so",
    "android.hardware.nfc-V1-ndk.so",
    "vendor.nxp.hardware.nfc@1.0.so",
    "vendor.nxp.hardware.nfc@1.1.so",
    "vendor.nxp.hardware.nfc@2.0.so",
    "vendor.nxp.nxpnfc_aidl-V1-ndk.so",
}


def run(cmd: list[str], **kwargs) -> None:
    print("+", " ".join(str(x) for x in cmd[:4]), "..." if len(cmd) > 4 else "")
    subprocess.run(cmd, check=True, **kwargs)


def resign(src: Path, out: Path) -> None:
    if not src.is_file():
        raise FileNotFoundError(src)
    out.parent.mkdir(parents=True, exist_ok=True)
    run([str(APKSIGNER), "sign",
         "--key", str(KEY), "--cert", str(CERT),
         "--v1-signing-enabled", "true",
         "--v2-signing-enabled", "true",
         "--v3-signing-enabled", "true",
         "--v4-signing-enabled", "false",
         "--in", str(src), "--out", str(out)],
        stdout=subprocess.DEVNULL)


def build_nfc_stub() -> None:
    """编译 android.app.IWindowSecureChangeListener 最小兼容桩并生成 dex。"""
    src_dir = ROOT / "compat/nfc-stub/src"
    work = ROOT / "build/nfc-stub"
    classes, dex = work / "classes", work / "dex"
    if classes.exists():
        shutil.rmtree(classes)
    if dex.exists():
        shutil.rmtree(dex)
    classes.mkdir(parents=True)
    dex.mkdir(parents=True)
    srcs = [str(p) for p in src_dir.rglob("*.java")]
    run([str(JAVAC), "-encoding", "UTF-8", "-source", "11", "-target", "11",
         "-classpath", str(ANDROID_JAR), "-d", str(classes)] + srcs,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    classfiles = [str(p) for p in classes.rglob("*.class")]
    run([str(D8), "--lib", str(ANDROID_JAR), "--min-api", "28",
         "--output", str(dex)] + classfiles,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"[stub] nfc compat stub dex -> {dex / 'classes.dex'}")


def merge_shared_lib() -> None:
    """合并 com.xiaomi.nfc.jar + miui-framework.jar（不合并 miuix.jar）。

    重要（v0.4.2）：miuix.jar 内打包了 AndroidX/Startup 及 Oplus 混淆副本（如 k1.a/k1.b），
    并且其资源常量指向 HyperOS 的 0x66 共享资源包。共享库 ClassLoader 优先级高于应用自身 dex，
    若合并进来会遮蔽 NQNfcNci / MITSMClient 自带的 androidx.startup.*（后者指向应用 0x7f 资源），
    启动 InitializationProvider 时 getString(0x66100022) 必崩。
    对 NQNfcNci / MITSMClient 的引用分析显示：两者需要的非 Android 类仅来自 miui-framework.jar，
    miuix.jar 未提供任何它们缺失的类，因此共享库只合并 miui-framework.jar。
    """
    src_name = STAGING / "system_ext/framework/com.xiaomi.nfc.jar"
    miui = STAGING / "system_ext/framework/miui-framework.jar"
    out = MOD / "system/system_ext/framework/com.xiaomi.nfc.jar"
    out.parent.mkdir(parents=True, exist_ok=True)

    def read_dexes(jar: Path) -> list[bytes]:
        with zipfile.ZipFile(jar) as z:
            names = [n for n in z.namelist()
                     if n.startswith("classes") and n.endswith(".dex")]
            def key(n: str) -> int:
                if n == "classes.dex":
                    return 1
                return int(n[len("classes"):-len(".dex")])
            names.sort(key=key)
            if not names:
                raise RuntimeError(f"no classes*.dex in {jar}")
            return [z.read(n) for n in names]

    dexes: list[bytes] = []
    for jar in (src_name, miui):
        dexes.extend(read_dexes(jar))
    # v0.4.3: NQNfcNci 引用 HyperOS 隐藏接口 android.app.IWindowSecureChangeListener$Stub，
    # 追加最小 Binder 兼容桩 dex；否则 NfcService 构造即 NoClassDefFoundError。
    stub_dex = ROOT / "build/nfc-stub/dex/classes.dex"
    if stub_dex.exists():
        dexes.append(stub_dex.read_bytes())
    else:
        print("[jar] WARN: build/nfc-stub/dex/classes.dex missing; run build_nfc_stub() first", file=sys.stderr)
    print(f"[jar] merging {len(dexes)} dexes into com.xiaomi.nfc.jar")

    tmp = out.with_suffix(".jar.tmp")
    with zipfile.ZipFile(src_name) as z:
        manifest = (z.read("META-INF/MANIFEST.MF")
                    if "META-INF/MANIFEST.MF" in z.namelist()
                    else b"Manifest-Version: 1.0\r\n\r\n")
    with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr("META-INF/MANIFEST.MF", manifest)
        for i, dex in enumerate(dexes):
            name = "classes.dex" if i == 0 else f"classes{i + 1}.dex"
            z.writestr(name, dex)
    tmp.replace(out)


def write_privapp_permissions() -> None:
    """按各 APK 实际 uses-permission 生成 privapp allowlist（含 CN 版新增权限）。"""
    perm_dst = MOD / "system/system_ext/etc/permissions"
    perm_dst.mkdir(parents=True, exist_ok=True)
    for pkg, (apk_rel, xml_name) in PRIVAPP_PACKAGES.items():
        apk = MOD / apk_rel
        out = subprocess.run([str(AAPT2), "dump", "permissions", str(apk)],
                             text=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout
        perms = sorted({line.split("name='", 1)[1].split("'", 1)[0]
                        for line in out.splitlines() if line.startswith("uses-permission: name='")})
        lines = ['<?xml version="1.0" encoding="utf-8"?>',
                 '<!-- Generated by tools/prepare-los-v05.py from the bundled CN APK manifest -->',
                 '<permissions>',
                 f'    <privapp-permissions package="{pkg}">']
        lines += [f'        <permission name="{p}"/>' for p in perms]
        lines += ['    </privapp-permissions>', '</permissions>', '']
        (perm_dst / xml_name).write_text("\n".join(lines), encoding="utf-8")
        print(f"[perm] {pkg}: {len(perms)} permissions -> {xml_name}")


def copy_cn_runtime_configs() -> None:
    """CN 账号/云服务/相册/云盘的非 APEX 运行配置：sysconfig + default-permissions。"""
    # 旧路径清掉，防止模块热覆盖升级时 PackageManager 扫描到同包名两份 APK
    for d in OLD_DIRS:
        if d.exists():
            shutil.rmtree(d)
            print(f"[clean] old dir {d.relative_to(ROOT)}")

    sysconf = MOD / "system/etc/sysconfig"
    sysconf.mkdir(parents=True, exist_ok=True)
    (sysconf / "config-xiaomi-cn-sync.xml").write_text("""<?xml version="1.0" encoding="utf-8"?>
<config>
    <hidden-api-whitelisted-app package="com.xiaomi.account"/>
    <hidden-api-whitelisted-app package="com.miui.cloudservice"/>
    <hidden-api-whitelisted-app package="com.miui.gallery"/>
    <hidden-api-whitelisted-app package="com.miui.newmidrive"/>
    <allow-in-power-save package="com.miui.cloudservice"/>
    <allow-in-power-save package="com.miui.gallery"/>
    <allow-in-power-save package="com.miui.newmidrive"/>
</config>
""", encoding="utf-8")
    # reiryuki MiuiGallery CN 模块中的相册 sysconfig / 默认权限可直接复用
    src_sys = ROOT / "refs/reiryuki-gallery/system/etc/sysconfig/config-com.miui.gallery.xml"
    if src_sys.is_file():
        shutil.copy2(src_sys, sysconf / "config-com.miui.gallery.xml")
    dflt = MOD / "system/etc/default-permissions"
    dflt.mkdir(parents=True, exist_ok=True)
    src_dflt = ROOT / "refs/reiryuki-gallery/system/etc/default-permissions/default-com.miui.gallery.xml"
    if src_dflt.is_file():
        shutil.copy2(src_dflt, dflt / "default-permissions-com.miui.gallery.xml")
    print("[config] sysconfig + default-permissions written")


def copy_muyu_assets() -> None:
    fw_dst = MOD / "system/system_ext/framework"
    fw_dst.mkdir(parents=True, exist_ok=True)
    shutil.copy2(MUYU / "system/system_ext/framework/micloud-sdk.jar",
                 fw_dst / "micloud-sdk.jar")
    perm_dst = MOD / "system/system_ext/etc/permissions"
    perm_dst.mkdir(parents=True, exist_ok=True)
    shutil.copy2(MUYU / "system/system_ext/etc/permissions/micloud-sdk.xml",
                 perm_dst / "micloud-sdk.xml")
    files_dst = MOD / "files"
    files_dst.mkdir(parents=True, exist_ok=True)
    shutil.copy2(MUYU / "files/MuyuMiCloudPerms.apk",
                 files_dst / "MuyuMiCloudPerms.apk")


def extract_nfc_libs() -> None:
    apk = MOD / "system/system_ext/priv-app/NQNfcNci/NQNfcNci.apk"
    apex_lib_dir = MOD / "nfc_libs/arm64"
    system_lib_dir = MOD / "system/system_ext/lib64"
    if apex_lib_dir.exists():
        shutil.rmtree(apex_lib_dir)
    if system_lib_dir.exists():
        shutil.rmtree(system_lib_dir)
    apex_lib_dir.mkdir(parents=True, exist_ok=True)
    system_lib_dir.mkdir(parents=True, exist_ok=True)
    count_all = count_extra = 0
    with zipfile.ZipFile(apk) as z:
        for name in z.namelist():
            if not name.startswith("lib/arm64-v8a/") or not name.endswith(".so"):
                continue
            base = Path(name).name
            data = z.read(name)
            (apex_lib_dir / base).write_bytes(data)
            count_all += 1
            if base in EXTRA_LIB_NAMES:
                (system_lib_dir / base).write_bytes(data)
                count_extra += 1
    print(f"[libs] NQNfcNci arm64 libs: {count_all} -> nfc_libs/arm64, {count_extra} extra -> system_ext/lib64")


def build_lsposed() -> Path:
    if BUILD.exists():
        shutil.rmtree(BUILD)
    for d in (BUILD / "api", BUILD / "stubs", BUILD / "classes", BUILD / "dex", BUILD / "gen"):
        d.mkdir(parents=True, exist_ok=True)

    # 1) 编译 Xposed API 编译期桩 + 隐藏 API 编译期桩（都不打进模块 APK）
    api_srcs = [str(p) for p in (LSPOSED_SRC / "api-stubs").rglob("*.java")]
    run([str(JAVAC), "-encoding", "UTF-8", "-source", "11", "-target", "11",
         "-d", str(BUILD / "api")] + api_srcs,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    stub_srcs = [str(p) for p in (LSPOSED_SRC / "compile-stubs-src").rglob("*.java")]
    run([str(JAVAC), "-encoding", "UTF-8", "-source", "11", "-target", "11",
         "-classpath", str(ANDROID_JAR), "-d", str(BUILD / "stubs")] + stub_srcs,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # 2) 编译 XposedInit + compat shims
    srcs = [str(p) for p in (LSPOSED_SRC / "src").rglob("*.java")]
    srcs += [str(p) for p in (LSPOSED_SRC / "compat-src").rglob("*.java")]
    argfile = BUILD / "javac_sources.txt"
    argfile.write_text("\n".join(srcs) + "\n")
    cp = f"{ANDROID_JAR}:{BUILD / 'api'}:{BUILD / 'stubs'}"
    run([str(JAVAC), "-encoding", "UTF-8", "-source", "11", "-target", "11",
         "-classpath", cp, "-d", str(BUILD / "classes"), f"@{argfile}"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # 3) d8
    classes = [str(p) for p in (BUILD / "classes").rglob("*.class")]
    classfile = BUILD / "d8_classes.txt"
    classfile.write_text("\n".join(classes) + "\n")
    run([str(D8), "--lib", str(ANDROID_JAR), "--min-api", "28",
         "--output", str(BUILD / "dex"), f"@{classfile}"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # 4) aapt2 link（带 assets/xposed_init）
    run([str(AAPT2), "compile", "--dir", str(LSPOSED_SRC / "res"),
         "-o", str(BUILD / "res.zip")], stdout=subprocess.DEVNULL)
    run([str(AAPT2), "link", "-o", str(BUILD / "unsigned.apk"),
         "-I", str(ANDROID_JAR),
         "--manifest", str(LSPOSED_SRC / "AndroidManifest.xml"),
         "-A", str(LSPOSED_SRC / "assets"),
         "--java", str(BUILD / "gen"),
         "--min-sdk-version", "28", "--target-sdk-version", "36",
         "--version-code", "5", "--version-name", "0.5",
         str(BUILD / "res.zip")], stdout=subprocess.DEVNULL)

    # 5) 打 classes.dex 进 APK
    with zipfile.ZipFile(BUILD / "unsigned.apk") as zin, \
            zipfile.ZipFile(BUILD / "withdex-unaligned.apk", "w") as zout:
        for item in zin.infolist():
            if item.filename == "classes.dex":
                continue
            zout.writestr(item, zin.read(item.filename))
        zout.write(BUILD / "dex/classes.dex", "classes.dex")

    run([str(ZIPALIGN), "-f", "-p", "4",
         str(BUILD / "withdex-unaligned.apk"), str(BUILD / "aligned.apk")],
        stdout=subprocess.DEVNULL)

    ks = BUILD / "debug.keystore"
    if not ks.exists():
        run([str(KEYTOOL), "-genkeypair", "-keystore", str(ks),
             "-storepass", "android", "-alias", "androiddebugkey", "-keypass", "android",
             "-dname", "CN=Android Debug,O=Android,C=US",
             "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    out = BUILD / "XiaomiPortLsposed.apk"
    run([str(APKSIGNER), "sign", "--ks", str(ks),
         "--ks-pass", "pass:android", "--key-pass", "pass:android",
         "--ks-key-alias", "androiddebugkey",
         "--v1-signing-enabled", "true", "--v2-signing-enabled", "true",
         "--v3-signing-enabled", "true", "--v4-signing-enabled", "false",
         "--out", str(out), str(BUILD / "aligned.apk")],
        stdout=subprocess.DEVNULL)

    files_dir = MOD / "files"
    files_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(out, files_dir / "XiaomiPortLsposed.apk")
    # 同一份 dex 作为系统 framework jar，供父 ClassLoader 在任意目标进程加载
    (MOD / "system/framework").mkdir(parents=True, exist_ok=True)
    shutil.copy2(out, MOD / "system/framework/miui-compat-fix.jar")
    return out


def main() -> int:
    for p in (KEY, CERT, APKSIGNER, AAPT2, D8, ZIPALIGN, JAVAC, KEYTOOL, ANDROID_JAR):
        if not p.exists():
            print(f"缺少工具/密钥: {p}", file=sys.stderr)
            return 1

    for rel_out, src in NFC_RESIGN_APKS.items():
        resign(src, MOD / rel_out)
        print(f"[resign nfc] {rel_out} <- {src.name}")
    for rel_out, src in STOCK_UNMODIFIED_APKS.items():
        dst = MOD / rel_out
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        print(f"[stock signed] {rel_out} <- {src.name}")

    # UPTsmService 保持 UnionPay 原签，从 staging 复制一份确保存在
    upt = STAGING / "product/app/UPTsmService/UPTsmService.apk"
    if upt.exists():
        dst = MOD / "system/system_ext/app/UPTsmService/UPTsmService.apk"
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():
            shutil.copy2(upt, dst)

    # UPTsmService 的原生库在 stock 里位于 app 目录外的 lib/arm64（不在 APK 里或需同目录提取），
    # 必须一起放进 /system_ext/app/UPTsmService/lib/arm64，否则银联 TSM 服务加载 libuptsmaddonmi 等会失败。
    upt_lib_src = STAGING / "product/app/UPTsmService/lib/arm64"
    if upt_lib_src.is_dir():
        upt_lib_dst = MOD / "system/system_ext/app/UPTsmService/lib/arm64"
        if upt_lib_dst.exists():
            shutil.rmtree(upt_lib_dst)
        shutil.copytree(upt_lib_src, upt_lib_dst)
        print(f"[copy] UPTsmService arm64 libs: {len(list(upt_lib_dst.glob('*.so')))}")

    for name in ("miui-framework.jar", "miuix.jar"):
        src = STAGING / "system_ext/framework" / name
        dst = MOD / "system/system_ext/framework" / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

    build_nfc_stub()
    merge_shared_lib()
    print("[jar] com.xiaomi.nfc.jar merged")
    copy_muyu_assets()
    print("[copy] muyu micloud-sdk / MuyuMiCloudPerms.apk")
    copy_cn_runtime_configs()
    write_privapp_permissions()
    extract_nfc_libs()
    apk = build_lsposed()
    print(f"[apk] LSPosed module: {apk.relative_to(ROOT)}")
    print("[OK] v0.5 CN assets ready")
    return 0


if __name__ == "__main__":
    sys.exit(main())