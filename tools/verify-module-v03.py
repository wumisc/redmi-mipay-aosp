#!/usr/bin/env python3
"""模块自检（v0.3 LOS 24 兼容版）：
- 路径、.replace 占位、permissions XML 库路径
- APK 重签结果：NQNfcNci / MITSMClient / MINextpay / MIpay 必须都是 LOS testkey；
  UPTsmService 保持 China UnionPay 原签
- com.xiaomi.nfc.jar 必须是 3 dex 合并包（classes/classes2/classes3）
- permissions XML 引用的每个 jar 存在且非空
"""
from __future__ import annotations

import hashlib
import subprocess
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "module"
APKSIGNER = Path.home() / "tools/android-sdk/build-tools/37.0.0/apksigner"

TESTKEY_SHA256 = "a40da80a59d170caa950cf15c18c454d47a39b26989d8b640ecd745ba71bf5dc"
UNIONPAY_SHA256 = "5f6b3d22859624a8de36f95d03ae2ff7581a1daabb230c62aed9470a54414845"

MUST_EXIST = [
    "system/system_ext/priv-app/NQNfcNci/NQNfcNci.apk",
    "system/system_ext/priv-app/MITSMClient/MITSMClient.apk",
    "system/system_ext/app/MINextpay/MINextpay.apk",
    "system/system_ext/app/UPTsmService/UPTsmService.apk",
    "system/system_ext/app/MIpay/MIpay.apk",
    "system/system_ext/framework/miui-framework.jar",
    "system/system_ext/framework/miuix.jar",
    "system/system_ext/framework/com.nxp.nfc.nq.jar",
    "system/system_ext/framework/com.xiaomi.nfc.jar",
    "system/system_ext/etc/permissions/com.nxp.nfc.nq.xml",
    "system/system_ext/etc/permissions/com.xiaomi.nfc.xml",
    "system/system_ext/etc/permissions/privapp-permissions-nqnfcnci.xml",
    "system/system_ext/etc/permissions/privapp-permissions-mitsmclient.xml",
    "system/system_ext/etc/permissions/miui-nfc-compat.xml",
    "system/framework/com.android.nfc_extras.jar",
    "system/framework/com.tms.nfc.jar",
    "system/etc/permissions/com.android.nfc_extras.xml",
    "system/priv-app/NfcNci/.replace",
    "system/app/NfcNci/.replace",
    "system/system_ext/app/NfcNci/.replace",
    "system/system_ext/priv-app/NfcNci/.replace",
]
MUST_NOT_EXIST = [
    "system/product",
    "system/product/pangu",
    "system/system_ext/etc/permissions/com.nxp.nfc.nq.xml.orig",
]
LIB_FILES = {
    "com.nxp.nfc.nq.xml": "com.nxp.nfc.nq.jar",
    "com.xiaomi.nfc.xml": "com.xiaomi.nfc.jar",
    "com.nxp.nfc.xml": "com.nxp.nfc.jar",
    "com.st.android.nfc_extensions.xml": "com.st.android.nfc_extensions.jar",
    "com.st.android.nfc_extensions_16.xml": "com.st.android.nfc_extensions_16.jar",
}
APK_CERTS = {
    "system/system_ext/priv-app/NQNfcNci/NQNfcNci.apk": TESTKEY_SHA256,
    "system/system_ext/priv-app/MITSMClient/MITSMClient.apk": TESTKEY_SHA256,
    "system/system_ext/app/MINextpay/MINextpay.apk": TESTKEY_SHA256,
    "system/system_ext/app/MIpay/MIpay.apk": TESTKEY_SHA256,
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
            return line.split("digest:", 1)[1].strip().lower()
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

    # XML 路径检查：必须指向 /system_ext/framework/ 或 /system/framework/
    for xml_name, jar in LIB_FILES.items():
        p = MOD / "system/system_ext/etc/permissions" / xml_name
        if not p.exists():
            continue
        text = p.read_text(encoding="utf-8")
        if f"/system_ext/framework/{jar}" not in text:
            print(f"[FAIL] {xml_name} 未指向 /system_ext/framework/{jar}")
            ok = False
        if "/system/system_ext/" in text:
            print(f"[FAIL] {xml_name} 还残留 /system/system_ext/ 旧路径")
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
        else:
            print(f"[warn] 未找到 apksigner，跳过证书校验 {rel}")

    # com.xiaomi.nfc.jar 必须含 3 个 dex（LOS bootclasspath 缺 miui/miuix 的兼容层）
    merged = MOD / "system/system_ext/framework/com.xiaomi.nfc.jar"
    if merged.exists():
        with zipfile.ZipFile(merged) as z:
            names = set(z.namelist())
            dexes = ["classes.dex", "classes2.dex", "classes3.dex"]
            for d in dexes:
                if d not in names:
                    print(f"[FAIL] com.xiaomi.nfc.jar 缺少 {d}")
                    ok = False
                elif z.read(d)[:4] != b"dex\n":
                    print(f"[FAIL] com.xiaomi.nfc.jar {d} 不是 dex")
                    ok = False
            print(f"[info] com.xiaomi.nfc.jar dex={[n for n in sorted(names) if n.endswith('.dex')]}")

    # XML parse
    for xml in MOD.glob("system/**/permissions/*.xml"):
        try:
            ET.parse(xml)
        except Exception as e:
            print(f"[FAIL] XML 解析失败 {xml.relative_to(MOD)}: {e}")
            ok = False

    print("[OK]" if ok else "[FAILED]")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())