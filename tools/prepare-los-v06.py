#!/usr/bin/env python3
"""构建 v0.6「Athens 致敬版：AOSP NFC + mi_nfc + CN 全栈」LineageOS 24 模块资产（幂等可重跑）。

基于 Athens (YuanHuakk/athens_manifest, Apache-2.0) 的非 stock NFC 路线：
1. 保留 AOSP/Lineage 24 的 com.android.nfc 与 NfcNciApex，不再替换 APEX、不再注入 NQNfcNci、
   不再用 .replace 隐藏 AOSP NFC（旧卡点 HIDL INfc::getService() 因此消失）。
2. 自编 system_ext 特权应用 NfcCompat（io.github.wumisc.minfc，sharedUserId android.uid.nfc，
   nfc 证书签名，persistent/directBootAware），在 NFC UID 里向 ServiceManager 注册 mi_nfc；
   其 IMiNfcAdapter 事务号与国行 com.xiaomi.nfc.jar 的 29 方法接口严格对齐。
3. 用 com.nxp.nfc.nq.xml + 同字节 com.nxp.nfc.nq.jar 别名指向现代 com.nxp.nfc.jar（Athens 同款做法），使 NxpNfcAdapter 走
   AOSP NfcOemExtension / sendVendorNciMessage，而不再走 AOSP 已删除的 vendor interface。
4. CN MITSMClient 26.12.15.403.f 用 tools/patch-tsm-athens.py 打补丁：manifest 为 3 个
   signature 权限增加 knownCerts（小米原签）与 signature|privileged|knownSigner，同时在
   TSMFeatureProvider.call 里放行原签 com.mipay.wallet 的 feature 查询；随后用 nfc 证书重签。
5. 国内版账号/云服务/相册/云盘/钱包/Nextpay 资产与 LSPosed 兼容模块保持 v0.5 全栈，统一 nfc 重签
   或保留小米/银联原签；LSPosed 升到 0.6，父 ClassLoader 改注入现代 com.nxp.nfc.jar。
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
# 模块 APK 的签名密钥必须跨构建固定，否则 build_lsposed() 清理 build/ 后重新生成密钥，
# 设备上 pm install -r 会因 INSTALL_FAILED_UPDATE_INCOMPATIBLE 永远无法升级。
LSPOSED_KEYSTORE = ROOT / "keys/xiaomiport-debug.keystore"

# v0.5 国内版全栈资产（CN OTA / 用户提供 / 国内应用源），所有非钱包组件统一重签 nfc 证书，
# 保持与已安装的 v0.4.x 模块包（同为 nfc 证书）签名一致，避免系统应用升级签名冲突。
NFC_RESIGN_APKS = {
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
    <hidden-api-whitelisted-app package="com.miui.tsmclient"/>
    <hidden-api-whitelisted-app package="com.mipay.wallet"/>
    <hidden-api-whitelisted-app package="com.miui.nextpay"/>
    <hidden-api-whitelisted-app package="io.github.wumisc.minfc"/>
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


def build_compat_shared_dex() -> Path:
    """Compile the AOSP compat shims (pubsub, IdProviderImpl, MiuiBuild, Build...) into a standalone dex."""
    work = ROOT / "build/compat-lib"
    if work.exists():
        shutil.rmtree(work)
    for d in (work / "classes", work / "dex"):
        d.mkdir(parents=True, exist_ok=True)
    srcs = [str(p) for p in (LSPOSED_SRC / "compat-src").rglob("*.java")]
    argfile = work / "sources.txt"
    argfile.write_text("\n".join(srcs) + "\n")
    cp = f"{ANDROID_JAR}:{BUILD / 'stubs'}"
    run([str(JAVAC), "-encoding", "UTF-8", "-source", "11", "-target", "11",
         "-classpath", cp, "-d", str(work / "classes"), f"@{argfile}"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    classes = [str(p) for p in (work / "classes").rglob("*.class")]
    classfile = work / "d8_classes.txt"
    classfile.write_text("\n".join(classes) + "\n")
    run([str(D8), "--lib", str(ANDROID_JAR), "--classpath", str(BUILD / "stubs"),
         "--min-api", "28", "--output", str(work / "dex"), f"@{classfile}"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    dex = work / "dex/classes.dex"
    if not dex.exists():
        raise RuntimeError("compat shared dex missing")
    print(f"[compat] shared dex built: {dex} ({dex.stat().st_size} bytes)")
    return dex


def merge_micloud_sdk(compat_dex: Path) -> None:
    """Append compat shims as classes2.dex to micloud-sdk.jar (declared by account/TSM/Gallery/Drive)."""
    dst = MOD / "system/system_ext/framework/micloud-sdk.jar"
    # Always start from the pristine muyu jar so repeated runs never stack classes2/3.
    src = MUYU / "system/system_ext/framework/micloud-sdk.jar"
    tmp = dst.with_suffix(".jar.new")
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(tmp, "w") as zout:
        for entry in zin.infolist():
            if entry.filename.startswith("classes") and entry.filename.endswith(".dex") and entry.filename != "classes.dex":
                continue
            zout.writestr(entry, zin.read(entry.filename))
        zout.write(compat_dex, "classes2.dex")
    tmp.replace(dst)
    print(f"[compat] merged compat shims into micloud-sdk.jar ({dst.stat().st_size} bytes)")


def merge_http_legacy_jar(compat_dex: Path) -> None:
    """Append compat shims as classes2.dex to /system/framework/org.apache.http.legacy.jar.

    CN MIpay does not declare <uses-library micloud-sdk>, but it does declare
    org.apache.http.legacy; this exposes IdProviderImpl / miui.os.Build to wallet
    without touching its stock Xiaomi signature.
    """
    src = ROOT / "refs/aosp/org.apache.http.legacy.jar"
    dst = MOD / "system/framework/org.apache.http.legacy.jar"
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(".jar.new")
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(tmp, "w") as zout:
        for entry in zin.infolist():
            if entry.filename.startswith("classes") and entry.filename.endswith(".dex") and entry.filename != "classes.dex":
                continue
            zout.writestr(entry, zin.read(entry.filename))
        zout.write(compat_dex, "classes2.dex")
    tmp.replace(dst)
    print(f"[compat] merged compat shims into org.apache.http.legacy.jar ({dst.stat().st_size} bytes)")


def extract_system_native_libs() -> None:
    """Extract arm64-v8a .so from CN APKs into each system APK's sibling lib/arm64 directory."""
    targets = [
        (CN / "XiaomiAccount-R-26.01.30.00-87g.apk",
         MOD / "system/system_ext/priv-app/MIUIXiaomiAccount"),
        (CN / "CloudService-1.12.0.10.70-cn.apk",
         MOD / "system/system_ext/priv-app/MIUICloudService"),
        (MOD / "system/system_ext/priv-app/MITSMClient/MITSMClient.apk",
         MOD / "system/system_ext/priv-app/MITSMClient"),
        (CN / "MiuiGallery-4.3.1.21-cn.apk",
         MOD / "system/system_ext/priv-app/MiuiGallery"),
        (CN / "MiDrive-1.12.0.9.12-cn.apk",
         MOD / "system/system_ext/app/MiDrive"),
        (CN / "MINextpay-26.12.10.403.apk",
         MOD / "system/system_ext/app/MINextpay"),
        (CN / "MIpay-6.117.0.5812.2761.apk",
         MOD / "system/system_ext/app/MIpay"),
    ]
    for apk, app_dir in targets:
        if not apk.exists():
            print(f"[lib] WARN missing source APK: {apk}")
            continue
        lib_dst = app_dir / "lib/arm64"
        if lib_dst.exists():
            shutil.rmtree(lib_dst)
        lib_dst.mkdir(parents=True, exist_ok=True)
        count = 0
        total = 0
        with zipfile.ZipFile(apk) as z:
            for entry in z.infolist():
                if not entry.filename.startswith("lib/arm64-v8a/") or not entry.filename.endswith(".so"):
                    continue
                name = entry.filename.rsplit("/", 1)[-1]
                data = z.read(entry.filename)
                (lib_dst / name).write_bytes(data)
                count += 1
                total += len(data)
        if count == 0:
            lib_dst.rmdir()
        else:
            print(f"[lib] {app_dir.relative_to(MOD)}: extracted {count} arm64 libs ({total / 1e6:.1f} MB)")


def build_nfc_compat() -> Path:
    """编译 Athens 路线核心 NfcCompat（mi_nfc）并写入 system_ext/priv-app。"""
    src = ROOT / "compat/nfc-compat"
    work = ROOT / "build/nfc-compat"
    if work.exists():
        shutil.rmtree(work)
    for d in (work / "gen", work / "stub", work / "classes", work / "dex", work / "res"):
        d.mkdir(parents=True, exist_ok=True)
    aidl = BUILD_TOOLS / "aidl"
    java = Path("/home/user/tools/jdk/bin/javac")
    jar = Path("/home/user/tools/jdk/bin/jar")
    run([str(aidl), "-I", str(src / "src"), "-o", str(work / "gen"),
         str(src / "src/com/xiaomi/nfc/IMiNfcAdapter.aidl")])
    stubs = [str(p) for p in (src / "stubs").rglob("*.java")]
    run([str(java), "-encoding", "UTF-8", "-source", "8", "-target", "8",
         "-classpath", str(ANDROID_JAR), "-d", str(work / "stub")] + stubs,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    app_srcs = [str(work / "gen/com/xiaomi/nfc/IMiNfcAdapter.java"),
                str(src / "src/io/github/wumisc/minfc/NfcCompatApplication.java")]
    run([str(java), "-encoding", "UTF-8", "-source", "8", "-target", "8",
         "-classpath", f"{work / 'stub'}:{ANDROID_JAR}",
         "-d", str(work / "classes")] + app_srcs,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    run([str(jar), "cf", str(work / "app.jar"), "-C", str(work / "classes"), "."],
        stdout=subprocess.DEVNULL)
    run([str(D8), "--min-api", "28", "--lib", str(ANDROID_JAR),
         "--classpath", str(work / "stub"), "--output", str(work / "dex"),
         str(work / "app.jar")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    run([str(AAPT2), "compile", "--dir", str(src / "res"), "-o", str(work / "res.zip")],
        stdout=subprocess.DEVNULL)
    run([str(AAPT2), "link", "-o", str(work / "unsigned.apk"), "-I", str(ANDROID_JAR),
         "--manifest", str(src / "AndroidManifest.xml"), str(work / "res.zip")],
        stdout=subprocess.DEVNULL)
    with zipfile.ZipFile(work / "unsigned.apk") as zin, \
            zipfile.ZipFile(work / "withdex-unaligned.apk", "w") as zout:
        for item in zin.infolist():
            if item.filename == "classes.dex":
                continue
            zout.writestr(item, zin.read(item.filename))
        zout.write(work / "dex/classes.dex", "classes.dex")
    run([str(ZIPALIGN), "-f", "-P", "16", "4",
         str(work / "withdex-unaligned.apk"), str(work / "aligned.apk")],
        stdout=subprocess.DEVNULL)
    out = work / "NfcCompat.apk"
    run([str(APKSIGNER), "sign", "--key", str(KEY), "--cert", str(CERT),
         "--v1-signing-enabled", "true", "--v2-signing-enabled", "true",
         "--v3-signing-enabled", "true", "--v4-signing-enabled", "false",
         "--in", str(work / "aligned.apk"), "--out", str(out)],
        stdout=subprocess.DEVNULL)
    dst = MOD / "system/system_ext/priv-app/NfcCompat/NfcCompat.apk"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(out, dst)
    perm_dst = MOD / "system/system_ext/etc/permissions/privapp-permissions-io.github.wumisc.minfc.xml"
    shutil.copy2(src / "privapp-permissions-io.github.wumisc.minfc.xml", perm_dst)
    print(f"[nfc] NfcCompat built -> {dst.relative_to(ROOT)}")
    return out


def patch_and_resign_tsm() -> None:
    """按 Athens 方案打 CN MITSMClient 补丁（knownCerts + TSMFeatureProvider）后用 nfc 证书重签。"""
    sys.path.insert(0, str(ROOT / "tools"))
    from importlib import import_module
    patcher = import_module("patch-tsm-athens")
    work = ROOT / "build/tsm-cn-athens"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    unsigned = work / "MITSMClient-unsigned.apk"
    patcher.patch_apk(CN / "MITSMClient-26.12.15.403.f.apk", unsigned)
    aligned = work / "MITSMClient-aligned.apk"
    run([str(ZIPALIGN), "-f", "-P", "16", "4", str(unsigned), str(aligned)],
        stdout=subprocess.DEVNULL)
    dst = MOD / "system/system_ext/priv-app/MITSMClient/MITSMClient.apk"
    dst.parent.mkdir(parents=True, exist_ok=True)
    run([str(APKSIGNER), "sign", "--key", str(KEY), "--cert", str(CERT),
         "--v1-signing-enabled", "true", "--v2-signing-enabled", "true",
         "--v3-signing-enabled", "true", "--v4-signing-enabled", "false",
         "--in", str(aligned), "--out", str(dst)], stdout=subprocess.DEVNULL)
    print(f"[tsm] patched CN MITSMClient + reseigned nfc -> {dst.relative_to(ROOT)}")


def patch_and_resign_account() -> None:
    """Patch CN Xiaomi Account for AOSP (Intent.getMiuiFlags) and re-sign with nfc certificate."""
    sys.path.insert(0, str(ROOT / "tools"))
    from importlib import import_module
    patcher = import_module("patch-account-aosp")
    work = ROOT / "build/account-cn-aosp"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    unsigned = work / "XiaomiAccount-unsigned.apk"
    patcher.patch_apk(CN / "XiaomiAccount-R-26.01.30.00-87g.apk", unsigned)
    aligned = work / "XiaomiAccount-aligned.apk"
    run([str(ZIPALIGN), "-f", "-P", "16", "4", str(unsigned), str(aligned)],
        stdout=subprocess.DEVNULL)
    dst = MOD / "system/system_ext/priv-app/MIUIXiaomiAccount/MIUIXiaomiAccount.apk"
    dst.parent.mkdir(parents=True, exist_ok=True)
    run([str(APKSIGNER), "sign", "--key", str(KEY), "--cert", str(CERT),
         "--v1-signing-enabled", "true", "--v2-signing-enabled", "true",
         "--v3-signing-enabled", "true", "--v4-signing-enabled", "false",
         "--in", str(aligned), "--out", str(dst)], stdout=subprocess.DEVNULL)
    print(f"[account] patched CN XiaomiAccount + reseigned nfc -> {dst.relative_to(ROOT)}")


def patch_secure_element() -> None:
    """Patch AOSP SecureElement.apk (fullaccess OMAPI) and sign with AOSP platform test key."""
    sys.path.insert(0, str(ROOT / "tools"))
    from importlib import import_module
    patcher = import_module("patch-secure-element")
    work = ROOT / "build/se-cn-aosp"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    unsigned = work / "SecureElement-unsigned.apk"
    patcher.patch_apk(ROOT / "refs/aosp/SecureElement.apk", unsigned)
    aligned = work / "SecureElement-aligned.apk"
    run([str(ZIPALIGN), "-f", "-p", "4", str(unsigned), str(aligned)], stdout=subprocess.DEVNULL)
    dst = MOD / "system/app/SecureElement/SecureElement.apk"
    dst.parent.mkdir(parents=True, exist_ok=True)
    run([str(APKSIGNER), "sign",
         "--key", str(ROOT / "keys/aosp/platform.pk8"),
         "--cert", str(ROOT / "keys/aosp/platform.x509.pem"),
         "--v1-signing-enabled", "true", "--v2-signing-enabled", "true",
         "--v3-signing-enabled", "true", "--v4-signing-enabled", "false",
         "--in", str(aligned), "--out", str(dst)], stdout=subprocess.DEVNULL)
    print(f"[se] patched SecureElement (platform cert) -> {dst.relative_to(ROOT)}")


def cleanup_old_nfc_stack() -> None:
    """移除 v0.5 之前 NQNfcNci/APEX 替换遗留，避免与 AOSP NFC 争抢 nfc UID/隐藏 NFC。"""
    paths = [
        MOD / "system/system_ext/priv-app/NQNfcNci",
        MOD / "system/system_ext/etc/permissions/privapp-permissions-nqnfcnci.xml",
        MOD / "nfc_libs",
        MOD / "system/system_ext/lib64",
        MOD / "system/priv-app/NfcNci",
        MOD / "system/app/NfcNci",
        MOD / "system/system_ext/app/NfcNci",
        MOD / "system/system_ext/priv-app/NfcNci",
    ]
    for path in paths:
        if path.is_dir():
            shutil.rmtree(path)
            print(f"[clean] removed dir {path.relative_to(ROOT)}")
        elif path.exists():
            path.unlink()
            print(f"[clean] removed file {path.relative_to(ROOT)}")
    perm = MOD / "system/system_ext/etc/permissions/com.nxp.nfc.nq.xml"
    perm.write_text("""<?xml version="1.0" encoding="utf-8"?>
<!-- v0.6 Athens-style: com.nxp.nfc.nq.jar contains the modern NXP jar,
     so NxpNfcAdapter uses AOSP NfcOemExtension / sendVendorNciMessage. -->
<permissions>
    <library name="com.nxp.nfc.nq"
        file="/system_ext/framework/com.nxp.nfc.nq.jar" />
</permissions>
""", encoding="utf-8")
    print("[nfc] com.nxp.nfc.nq -> com.nxp.nfc.jar")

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
         "--version-code", "10", "--version-name", "1.1",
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

    ks = LSPOSED_KEYSTORE
    ks.parent.mkdir(parents=True, exist_ok=True)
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

    cleanup_old_nfc_stack()
    for rel_out, src in NFC_RESIGN_APKS.items():
        resign(src, MOD / rel_out)
        print(f"[resign nfc] {rel_out} <- {src.name}")
    patch_and_resign_tsm()
    patch_and_resign_account()
    patch_secure_element()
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

    for name in ("com.nxp.nfc.jar", "miui-framework.jar", "miuix.jar"):
        src = STAGING / "system_ext/framework" / name
        dst = MOD / "system/system_ext/framework" / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    # Athens-style alias: the legacy com.nxp.nfc.nq library now resolves to the
    # same modern NXP implementation (AOSP NfcOemExtension / sendVendorNciMessage),
    # while com.nxp.nfc keeps the original path. Avoid pointing two libraries at
    # one jar path by storing an identical copy under the legacy file name.
    fw = MOD / "system/system_ext/framework"
    shutil.copy2(fw / "com.nxp.nfc.jar", fw / "com.nxp.nfc.nq.jar")
    print("[nfc] com.nxp.nfc.nq.jar <- modern com.nxp.nfc.jar")

    build_nfc_stub()
    merge_shared_lib()
    print("[jar] com.xiaomi.nfc.jar merged")
    copy_muyu_assets()
    print("[copy] muyu micloud-sdk / MuyuMiCloudPerms.apk")
    copy_cn_runtime_configs()
    write_privapp_permissions()
    nfc_apk = build_nfc_compat()
    print(f"[apk] NfcCompat module: {nfc_apk.relative_to(ROOT)}")
    apk = build_lsposed()
    print(f"[apk] LSPosed module: {apk.relative_to(ROOT)}")
    compat_dex = build_compat_shared_dex()
    merge_micloud_sdk(compat_dex)
    merge_http_legacy_jar(compat_dex)
    extract_system_native_libs()
    print("[OK] v0.9.0 CN + Athens AOSP NFC + compat shared dex + quick-swipe hooks ready")
    return 0


if __name__ == "__main__":
    sys.exit(main())