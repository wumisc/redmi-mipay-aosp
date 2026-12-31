#!/usr/bin/env python3
"""模块自检（v1.1.1：AOSP NFC + mi_nfc + CN 全栈 + 快捷刷卡 + HyperOS 按应用身份伪装 + 启动稳定性修复）：
- 确认旧 NQNfcNci / APEX 替换 / 隐藏 NfcNci 的残留已清除，AOSP NFC 路线无 .replace
- NfcCompat(io.github.wumisc.minfc) 已编译、nfc 签名、sharedUserId=android.uid.nfc、含 mi_nfc
- CN MITSMClient 已含 knownCerts(3 权限) + athensIsWalletFeatureCaller 特征提供者补丁并用 nfc 重签
- com.nxp.nfc.nq 库映射到现代 com.nxp.nfc.jar；com.xiaomi.nfc.jar 仍是 3 dex 合并包
- LSPosed 1.1 模块 APK 与 miui-compat-fix.jar 同步；含 Build/SystemProperties 身份伪装、shim-only/full-stack profile 与国内网络配置
"""
from __future__ import annotations

import subprocess
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "module"
APKSIGNER = Path.home() / "tools/android-sdk/build-tools/37.0.0/apksigner"
AAPT2 = Path.home() / "tools/android-sdk/build-tools/37.0.0/aapt2"

NFC_SHA256 = "fae9122a8721d6e2a196d2224dffcf773c9127e2bb956cbddb40b009192ffdfd"
XIAOMI_STOCK_SHA256 = "c9009d01ebf9f5d0302bc71b2fe9aa9a47a432bba17308a3111b75d7b2149025"
UNIONPAY_SHA256 = "5f6b3d22859624a8de36f95d03ae2ff7581a1daabb230c62aed9470a54414845"

MUST_EXIST = [
    "system/system_ext/priv-app/NfcCompat/NfcCompat.apk",
    "system/system_ext/priv-app/MITSMClient/MITSMClient.apk",
    "system/system_ext/app/MiuiSecurityCenterProxy/MiuiSecurityCenterProxy.apk",
    "system/system_ext/priv-app/MIUIXiaomiAccount/MIUIXiaomiAccount.apk",
    "system/system_ext/priv-app/MIUICloudService/MIUICloudService.apk",
    "system/system_ext/priv-app/MiuiGallery/MiuiGallery.apk",
    "system/system_ext/app/MiDrive/MiDrive.apk",
    "system/etc/sysconfig/config-xiaomi-cn-sync.xml",
    "system/etc/sysconfig/config-com.miui.gallery.xml",
    "system/etc/default-permissions/default-permissions-com.miui.gallery.xml",
    "system/system_ext/etc/permissions/privapp-permissions-com.miui.gallery.xml",
    "system/system_ext/etc/permissions/privapp-permissions-com.miui.newmidrive.xml",
    "system/system_ext/app/MINextpay/MINextpay.apk",
    "system/system_ext/app/UPTsmService/UPTsmService.apk",
    "system/system_ext/app/UPTsmService/lib/arm64/libuptsmaddonmi.so",
    "system/system_ext/app/UPTsmService/lib/arm64/libentryexpro.so",
    "system/system_ext/app/UPTsmService/lib/arm64/libuptsmservice.so",
    "system/system_ext/app/MIpay/MIpay.apk",
    "system/system_ext/framework/miui-framework.jar",
    "system/system_ext/framework/miuix.jar",
    "system/system_ext/framework/micloud-sdk.jar",
    "system/system_ext/framework/com.nxp.nfc.jar",
    "system/system_ext/framework/com.nxp.nfc.nq.jar",
    "system/system_ext/framework/com.xiaomi.nfc.jar",
    "system/system_ext/etc/permissions/com.nxp.nfc.nq.xml",
    "system/system_ext/etc/permissions/com.xiaomi.nfc.xml",
    "system/system_ext/etc/permissions/micloud-sdk.xml",
    "system/system_ext/etc/permissions/privapp-permissions-com.xiaomi.account.xml",
    "system/system_ext/etc/permissions/privapp-permissions-com.miui.cloudservice.xml",
    "system/system_ext/etc/permissions/privapp-permissions-io.github.wumisc.minfc.xml",
    "system/system_ext/etc/permissions/privapp-permissions-mitsmclient.xml",
    "system/system_ext/etc/permissions/miui-nfc-compat.xml",
    "system/framework/com.android.nfc_extras.jar",
    "system/framework/com.tms.nfc.jar",
    "system/framework/miui-compat-fix.jar",
    "system/etc/permissions/com.android.nfc_extras.xml",
    "system/etc/selinux/plat_service_contexts",
    "files/XiaomiPortLsposed.apk",
    "files/MuyuMiCloudPerms.apk",
    "files/empty",
    "post-fs-data.sh",
    "service.sh",
    "system.prop",
    "module.prop",
]
MUST_NOT_EXIST = [
    "system/product",
    "system/product/pangu",
    "system/system_ext/etc/permissions/com.nxp.nfc.nq.xml.orig",
    "system/system_ext/priv-app/MIUIXiaomiAccountGlobal",
    "system/system_ext/priv-app/MIUICloudServiceGlobal",
    "system/system_ext/priv-app/NQNfcNci",
    "system/system_ext/etc/permissions/privapp-permissions-nqnfcnci.xml",
    "nfc_libs",
    "system/system_ext/lib64",
    "system/priv-app/NfcNci",
    "system/app/NfcNci",
    "system/system_ext/app/NfcNci",
    "system/system_ext/priv-app/NfcNci",
]
LIB_FILES = {
    "com.nxp.nfc.nq.xml": "com.nxp.nfc.nq.jar",
    "com.xiaomi.nfc.xml": "com.xiaomi.nfc.jar",
    "com.nxp.nfc.xml": "com.nxp.nfc.jar",
    "com.st.android.nfc_extensions.xml": "com.st.android.nfc_extensions.jar",
    "com.st.android.nfc_extensions_16.xml": "com.st.android.nfc_extensions_16.jar",
    "micloud-sdk.xml": "micloud-sdk.jar",
}
APK_CERTS = {
    "system/system_ext/priv-app/NfcCompat/NfcCompat.apk": NFC_SHA256,
    "system/system_ext/app/MiuiSecurityCenterProxy/MiuiSecurityCenterProxy.apk": NFC_SHA256,
    "system/system_ext/priv-app/MITSMClient/MITSMClient.apk": NFC_SHA256,
    "system/system_ext/app/MINextpay/MINextpay.apk": XIAOMI_STOCK_SHA256,
    "system/system_ext/app/MIpay/MIpay.apk": XIAOMI_STOCK_SHA256,
    "system/system_ext/priv-app/MIUIXiaomiAccount/MIUIXiaomiAccount.apk": NFC_SHA256,
    "system/system_ext/priv-app/MIUICloudService/MIUICloudService.apk": NFC_SHA256,
    "system/system_ext/priv-app/MiuiGallery/MiuiGallery.apk": NFC_SHA256,
    "system/system_ext/app/MiDrive/MiDrive.apk": NFC_SHA256,
    "system/system_ext/app/UPTsmService/UPTsmService.apk": UNIONPAY_SHA256,
}


def apk_cert_sha256(apk: Path) -> str:
    if not APKSIGNER.exists():
        return ""
    out = subprocess.run(
        [str(APKSIGNER), "verify", "--print-certs", str(apk)],
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    ).stdout
    for line in out.splitlines():
        if "certificate SHA-256 digest:" in line:
            return line.split("digest:", 1)[1].strip().lower().replace(":", "")
    return ""


def main() -> int:
    ok = True
    for rel in MUST_EXIST:
        if not (MOD / rel).exists():
            print(f"[FAIL] 缺少 {rel}")
            ok = False
    for rel in MUST_NOT_EXIST:
        if (MOD / rel).exists():
            print(f"[FAIL] 不应存在 {rel}")
            ok = False

    # XML 路径检查
    for xml_name, jar in LIB_FILES.items():
        p = MOD / "system/system_ext/etc/permissions" / xml_name
        if not p.exists():
            continue
        text = p.read_text(encoding="utf-8")
        if f"/system_ext/framework/{jar}" not in text:
            print(f"[FAIL] {xml_name} 未指向 /system_ext/framework/{jar}")
            ok = False
        if not (MOD / "system/system_ext/framework" / jar).exists():
            print(f"[FAIL] 缺少 jar {jar}")
            ok = False

    # APK 完整性 + 证书
    for rel, expected in APK_CERTS.items():
        apk = MOD / rel
        if not apk.exists():
            continue
        with zipfile.ZipFile(apk) as z:
            names = z.namelist()
            if "AndroidManifest.xml" not in names or not any(n.startswith("classes") for n in names):
                print(f"[FAIL] {rel} 不是完整 APK")
                ok = False
        if APKSIGNER.exists():
            got = apk_cert_sha256(apk)
            if got != expected:
                print(f"[FAIL] {rel} 签名证书不符: got={got or 'verify failed'} expected={expected}")
                ok = False
            else:
                print(f"[info] {apk.name} signer={got[:16]}… OK")

    # com.xiaomi.nfc.jar 必须只含 3 个 dex：com.xiaomi.nfc + miui-framework + HyperOS 窗口安全监听兼容桩
    # （禁止合并 miuix.jar，避免 0x66 资源与 app 自带的 0x7f androidx.startup 类冲突）
    merged = MOD / "system/system_ext/framework/com.xiaomi.nfc.jar"
    if merged.exists():
        with zipfile.ZipFile(merged) as z:
            names = set(z.namelist())
            for d in ("classes.dex", "classes2.dex", "classes3.dex"):
                if d not in names:
                    print(f"[FAIL] com.xiaomi.nfc.jar 缺少 {d}")
                    ok = False
                elif z.read(d)[:4] != b"dex\n":
                    print(f"[FAIL] com.xiaomi.nfc.jar {d} 不是 dex")
                    ok = False
            for d in ("classes4.dex",):
                if d in names:
                    print(f"[FAIL] com.xiaomi.nfc.jar 不应包含 {d}（miuix.jar 会遮蔽应用自带类）")
                    ok = False
            if "classes3.dex" in names:
                stub = z.read("classes3.dex")
                for sig in (b"Landroid/app/IWindowSecureChangeListener;",
                            b"Landroid/app/IWindowSecureChangeListener$Stub;"):
                    if sig not in stub:
                        print(f"[FAIL] com.xiaomi.nfc.jar classes3.dex 缺少 {sig.decode()} 兼容桩")
                        ok = False
            print(f"[info] com.xiaomi.nfc.jar dex={[n for n in sorted(names) if n.endswith('.dex')]}")

    # com.nxp.nfc.nq.jar 必须是现代 com.nxp.nfc.jar 的同字节副本（Athens 同款别名）
    nq_jar = MOD / "system/system_ext/framework/com.nxp.nfc.nq.jar"
    nxp_jar = MOD / "system/system_ext/framework/com.nxp.nfc.jar"
    if nq_jar.exists() and nxp_jar.exists() and nq_jar.read_bytes() != nxp_jar.read_bytes():
        print("[FAIL] com.nxp.nfc.nq.jar 不是现代 com.nxp.nfc.jar 副本")
        ok = False

    # NfcCompat（mi_nfc）检查
    nfc_apk = MOD / "system/system_ext/priv-app/NfcCompat/NfcCompat.apk"
    if nfc_apk.exists():
        dump = subprocess.run([str(AAPT2), "dump", "xmltree", "--file", "AndroidManifest.xml", str(nfc_apk)],
                              text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout
        for needle in ('package="io.github.wumisc.minfc"',
                       'sharedUserId(0x0101000b)="android.uid.nfc"',
                       'persistent(0x0101000d)=true',
                       'defaultToDeviceProtectedStorage(0x01010504)=true',
                       'directBootAware(0x01010505)=true',
                       'com.nxp.nfc.nq'):
            if needle not in dump:
                print(f"[FAIL] NfcCompat Manifest 缺少 {needle}")
                ok = False
        with zipfile.ZipFile(nfc_apk) as z:
            dex = z.read("classes.dex")
            for token in (b"mi_nfc", b"Lcom/xiaomi/nfc/IMiNfcAdapter;", b"Landroid/nfc/NfcOemExtension;",
                          b"com.nxp.nfc.NxpNfcAdapter", b"getNxpNfcAdapter"):
                if token not in dex:
                    print(f"[FAIL] NfcCompat classes.dex 缺少 {token!r}")
                    ok = False
        print("[info] NfcCompat mi_nfc APK manifest/dex OK")

    # CN MITSMClient Athens 补丁检查
    tsm_apk = MOD / "system/system_ext/priv-app/MITSMClient/MITSMClient.apk"
    if tsm_apk.exists():
        dump = subprocess.run([str(AAPT2), "dump", "xmltree", "--file", "AndroidManifest.xml", str(tsm_apk)],
                              text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout
        if dump.count("knownCerts(0x0101062a)=") != 3:
            print("[FAIL] MITSMClient knownCerts 不是 3 个 TSM signature 权限")
            ok = False
        if dump.count("C9009D01EBF9F5D0302BC71B2FE9AA9A47A432BBA17308A3111B75D7B2149025") < 3:
            print("[FAIL] MITSMClient knownCerts 小米 SHA-256 不完整")
            ok = False
        if dump.count("0x08000012") < 3:
            print("[FAIL] MITSMClient protectionLevel 未设置为 signature|privileged|knownSigner")
            ok = False
        with zipfile.ZipFile(tsm_apk) as z:
            dex = z.read("classes.dex")
            if b"athensIsWalletFeatureCaller" not in dex:
                print("[FAIL] MITSMClient 缺少 TSMFeatureProvider wallet 补丁")
                ok = False
            if b"com.mipay.wallet" not in dex:
                print("[FAIL] MITSMClient 缺少 wallet 包名白名单")
                ok = False
        badging = subprocess.run([str(AAPT2), "dump", "badging", str(tsm_apk)],
                                 text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout
        if "versionCode='4366'" not in badging:
            print("[FAIL] MITSMClient versionCode 未提升到 4366（升级时 PMS 可能不刷新 knownCerts 定义）")
            ok = False
        print("[info] MITSMClient knownCerts(3) + TSMFeatureProvider patch + versionCode 4366 OK")

    # service_contexts 必须包含 mi_nfc 标签
    sc = MOD / "system/etc/selinux/plat_service_contexts"
    if sc.exists():
        data = sc.read_bytes()
        if b"mi_nfc" not in data and "mi_nfc".encode("utf-16le") not in data:
            print("[FAIL] plat_service_contexts 缺少 mi_nfc 标签")
            ok = False
        else:
            print("[info] plat_service_contexts mi_nfc entry OK")

    # LSPosed 模块 APK
    lsp = MOD / "files/XiaomiPortLsposed.apk"
    if lsp.exists():
        with zipfile.ZipFile(lsp) as z:
            names = set(z.namelist())
            if "assets/xposed_init" not in names:
                print("[FAIL] LSPosed 模块缺少 assets/xposed_init")
                ok = False
            else:
                entry = z.read("assets/xposed_init").decode("utf-8", "replace").strip()
                if entry != "io.github.wumisc.xiaomiport.XposedInit":
                    print(f"[FAIL] xposed_init 入口不对: {entry!r}")
                    ok = False
            if "classes.dex" not in names:
                print("[FAIL] LSPosed 模块缺少 classes.dex")
                ok = False
        dump = subprocess.run([str(AAPT2), "dump", "xmltree", "--file", "AndroidManifest.xml", str(lsp)],
                              text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout
        for needle in ("xposedmodule", "xposeddescription", "xposedminversion", "xposedscope", "io.github.wumisc.xiaomiport", 'versionName(0x0101021c)="1.2"'):
            if needle not in dump:
                print(f"[FAIL] LSPosed 模块 Manifest 缺少 {needle}")
                ok = False
        with zipfile.ZipFile(lsp) as z:
            dex = z.read("classes.dex")
            if b"com.nxp.nfc.jar" not in dex:
                print("[FAIL] LSPosed 0.7 未注入现代 com.nxp.nfc.jar")
                ok = False
            if b"com.nxp.nfc.nq.jar" in dex:
                print("[FAIL] LSPosed 1.1 仍残留旧 com.nxp.nfc.nq.jar 路径")
                ok = False
            for quick_needle in (b"com.miui.tsmclient.ui.quick.DoubleClickActivity",
                                 b"GestureLauncherService", b"dispatchInputEvent",
                                 b"double_click_power", b"com_miui_home",
                                 b"XiaomiPortQuickSwipe"):
                if quick_needle not in dex:
                    print(f"[FAIL] LSPosed 1.1 缺少快捷刷卡 hook 标记: {quick_needle!r}")
                    ok = False
            for profile_needle in (b"HyperOsCompatProfile", b"HyperOsIdentity", b"HyperOsIdentityMap",
                                   b"shim-only", b"full-stack", b"ro.build.fingerprint",
                                   b"ro.lineage.version", b"injectCompatClassLoader"):
                if profile_needle not in dex:
                    print(f"[FAIL] LSPosed 1.1 缺少兼容 profile 标记: {profile_needle!r}")
                    ok = False
        print("[info] LSPosed 1.2 module manifest/dex entries OK")

    # 兼容 jar 必须与模块 APK 同步（同一份 dex）
    compat = MOD / "system/framework/miui-compat-fix.jar"
    if compat.exists() and lsp.exists():
        if compat.read_bytes() != lsp.read_bytes():
            print("[FAIL] system/framework/miui-compat-fix.jar 与 files/XiaomiPortLsposed.apk 不一致")
            ok = False
        else:
            print("[info] miui-compat-fix.jar == XiaomiPortLsposed.apk OK")

    # privapp allowlist 包名与权限存在性
    priv_expect = {
        "privapp-permissions-com.xiaomi.account.xml": "com.xiaomi.account",
        "privapp-permissions-com.miui.cloudservice.xml": "com.miui.cloudservice",
        "privapp-permissions-com.miui.gallery.xml": "com.miui.gallery",
        "privapp-permissions-com.miui.newmidrive.xml": "com.miui.newmidrive",
        "privapp-permissions-mitsmclient.xml": "com.miui.tsmclient",
        "privapp-permissions-io.github.wumisc.minfc.xml": "io.github.wumisc.minfc",
    }
    for xml_name, pkg in priv_expect.items():
        p = MOD / "system/system_ext/etc/permissions" / xml_name
        if p.exists():
            try:
                root = ET.parse(p).getroot()
                found = [e for e in root.findall("privapp-permissions") if e.get("package") == pkg]
                min_perms = 1 if pkg == "io.github.wumisc.minfc" else 3
                if not found or len(found[0].findall("permission")) < min_perms:
                    print(f"[FAIL] {xml_name} 包名或权限数量异常")
                    ok = False
            except Exception as e:
                print(f"[FAIL] {xml_name} 解析失败: {e}")
                ok = False

    # XML parse
    for xml in list(MOD.glob("system/**/permissions/*.xml")) + list(MOD.glob("system/etc/sysconfig/*.xml")) + list(MOD.glob("system/etc/default-permissions/*.xml")):
        try:
            ET.parse(xml)
        except Exception as e:
            print(f"[FAIL] XML 解析失败 {xml.relative_to(MOD)}: {e}")
            ok = False

    # shell 脚本基本检查
    for sh in ("post-fs-data.sh", "service.sh", "customize.sh"):
        p = MOD / sh
        if not p.exists():
            continue
        r = subprocess.run(["sh", "-n", str(p)], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if r.returncode != 0:
            print(f"[FAIL] {sh} sh -n 失败: {r.stdout.strip()}")
            ok = False
        if not (p.stat().st_mode & 0o111):
            print(f"[FAIL] {sh} 缺少可执行权限")
            ok = False

    service_text = (MOD / "service.sh").read_text(encoding="utf-8") if (MOD / "service.sh").exists() else ""
    for marker in ("captive_portal_http_url", "connectivitycheck.platform.hicloud.com/generate_204",
                   "captive_portal_detection_enabled", "ntp_server", "ntp.aliyun.com",
                   "sync_auto_setting"):
        if marker not in service_text:
            print(f"[FAIL] service.sh 缺少国内网络/时间配置标记: {marker!r}")
            ok = False
    if "HyperOS per-app identity" not in service_text:
        print("[FAIL] service.sh 未更新 HyperOS 兼容 profile 版本说明")
        ok = False
    if "sleep 45" in service_text:
        print("[FAIL] service.sh 仍包含固定 sleep 45 启动等待")
        ok = False
    if "module overlay files:" not in service_text or "lsposed status:" not in service_text:
        print("[FAIL] service.sh 缺少挂载/LSPosed 启动诊断日志")
        ok = False

    pfd_text = (MOD / "post-fs-data.sh").read_text(encoding="utf-8") if (MOD / "post-fs-data.sh").exists() else ""
    for forbidden in ("mount_overlay_tmpfs", "prepare_stage", "mount -t overlay"):
        if forbidden in pfd_text:
            print(f"[FAIL] post-fs-data.sh 仍包含旧 tmpfs overlay 逻辑: {forbidden!r}")
            ok = False
    if "KernelSU magic mount only" not in pfd_text:
        print("[FAIL] post-fs-data.sh 未标明仅使用 KernelSU magic mount")
        ok = False

    mp = MOD / "module.prop"
    if mp.exists():
        text = mp.read_text(encoding="utf-8")
        if "v1.1.1-stability" not in text or "versionCode=20" not in text:
            print("[FAIL] module.prop 不是 v1.1.1-stability / versionCode=20")
            ok = False

    print("[OK]" if ok else "[FAILED]")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())