#!/usr/bin/env python3
"""LOS 24 (userdebug/test-keys) 兼容处理：

1. 用 LineageOS 24 build/target/product/security/testkey 重签 4 个 MIUI 签名的 APK。
   原因：NQNfcNci / MITSMClient 使用 sharedUserId=android.uid.nfc 且依赖
   seinfo=platform + mac_permissions.xml 映射到 nfc 域；原 MIUI 证书在 LOS 上
   既不是 platform 签名，也无法与 Lineage 的 android 包建立签名关系。
   MIpay / MINextpay 使用 MITSMClient 声明的 signature 级权限，必须与
   MITSMClient 保持同一签名，所以一起重签。
   UPTsmService 原为 China UnionPay 签名，不属于 MIUI 共享签名链，保持原样。

2. 把 miui-framework.jar + miuix.jar 的 dex 以 classes2.dex/classes3.dex
   合并进 com.xiaomi.nfc.jar（被 NQNfcNci 强制 uses-library、MITSMClient 可选
   uses-library 加载）。LOS 的 BOOTCLASSPATH 没有 miui-framework/miuix，
   这样无需改 bootclasspath 即可让 miui.* / miuix.* 类在应用类加载器可见。

原始 stock APK/JAR 保留在 staging/module/system 下，脚本幂等可重跑。
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "module"
STAGING = ROOT / "staging/module/system"
BUILD = ROOT / "refs/lineage_build"
KEY = BUILD / "target/product/security/testkey.pk8"
CERT = BUILD / "target/product/security/testkey.x509.pem"
APKSIGNER = Path.home() / "tools/android-sdk/build-tools/37.0.0/apksigner"

# module 相对路径 -> staging 原始 APK 路径
RESIGN_APKS = {
    "system/system_ext/priv-app/NQNfcNci/NQNfcNci.apk":
        "product/pangu/system/app/NQNfcNci/NQNfcNci.apk",
    "system/system_ext/priv-app/MITSMClient/MITSMClient.apk":
        "product/app/MITSMClient/MITSMClient.apk",
    "system/system_ext/app/MINextpay/MINextpay.apk":
        "product/app/MINextpay/MINextpay.apk",
    "system/system_ext/app/MIpay/MIpay.apk":
        "product/data-app/MIpay/MIpay.apk",
}


def resign(rel_out: str, rel_src: str) -> None:
    src = STAGING / rel_src
    out = MOD / rel_out
    if not src.exists():
        raise FileNotFoundError(src)
    out.parent.mkdir(parents=True, exist_ok=True)
    # 不加 --in-place；每次都从 stock 原件重签，保证幂等
    cmd = [
        str(APKSIGNER), "sign",
        "--key", str(KEY), "--cert", str(CERT),
        "--v1-signing-enabled", "true",
        "--v2-signing-enabled", "true",
        "--v3-signing-enabled", "true",
        "--v4-signing-enabled", "false",
        "--in", str(src), "--out", str(out),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    print(f"[resign] {rel_out}")


def merge_shared_lib() -> None:
    """classes.dex=com.xiaomi.nfc；classes2.dex=miui-framework；classes3.dex=miuix。"""
    src_name = STAGING / "system_ext/framework/com.xiaomi.nfc.jar"
    miui = STAGING / "system_ext/framework/miui-framework.jar"
    miuix = STAGING / "system_ext/framework/miuix.jar"
    out = MOD / "system/system_ext/framework/com.xiaomi.nfc.jar"
    out.parent.mkdir(parents=True, exist_ok=True)

    def read_dex(jar: Path) -> bytes:
        with zipfile.ZipFile(jar) as z:
            for name in ("classes.dex",):
                if name in z.namelist():
                    return z.read(name)
        raise RuntimeError(f"no classes.dex in {jar}")

    # 用临时文件，避免中途失败破坏 module 里的 jar
    tmp = out.with_suffix(".jar.tmp")
    with zipfile.ZipFile(src_name) as z:
        manifest = z.read("META-INF/MANIFEST.MF") if "META-INF/MANIFEST.MF" in z.namelist() else b"Manifest-Version: 1.0\r\n\r\n"
    with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr("META-INF/MANIFEST.MF", manifest)
        z.writestr("classes.dex", read_dex(src_name))
        z.writestr("classes2.dex", read_dex(miui))
        z.writestr("classes3.dex", read_dex(miuix))
    tmp.replace(out)
    print(f"[jar] {out.relative_to(ROOT)} (+classes2.dex miui-framework, +classes3.dex miuix)")


def main() -> int:
    if not KEY.exists() or not CERT.exists():
        print(f"缺少 LineageOS testkey: {KEY} / {CERT}", file=sys.stderr)
        return 1
    if not APKSIGNER.exists():
        print(f"缺少 apksigner: {APKSIGNER}", file=sys.stderr)
        return 1
    for rel_out, rel_src in RESIGN_APKS.items():
        resign(rel_out, rel_src)
    merge_shared_lib()
    print("[OK] LOS 24 兼容处理完成")
    return 0


if __name__ == "__main__":
    sys.exit(main())