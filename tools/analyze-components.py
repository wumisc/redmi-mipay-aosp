#!/usr/bin/env python3
"""Phase 2 静态分析：读取提取出的 APK，输出包信息、签名、原生库与 MIUI/miuix 依赖统计。
用法: python3 tools/analyze-components.py <staging/module/system> > ANALYSIS.md
"""
import os, sys, re, zipfile, hashlib
from collections import Counter

ROOT = sys.argv[1] if len(sys.argv) > 1 else "staging/module/system"
APK_NAMES = ("APK",)
NAME_HINTS = ("MITSMClient", "MINextPay", "MINextpay", "UPTsmService", "Nfc_st", "NfcNci", "TSMClient", "NextPay", "Mipay", "MIpay")
PATTERNS = {
    "miui.*": re.compile(rb"Lmiui/[A-Za-z0-9_/$]+"),
    "miuix.*": re.compile(rb"Lmiuix/[A-Za-z0-9_/$]+"),
    "com.miui.*": re.compile(rb"Lcom/miui/[A-Za-z0-9_/$]+"),
    "com.xiaomi.*": re.compile(rb"Lcom/xiaomi/[A-Za-z0-9_/$]+"),
    "com.st.android.nfc_extensions": re.compile(rb"Lcom/st/android/[A-Za-z0-9_/$]+"),
    "miui/nfc 权限字符串": re.compile(rb"com\.miui\.(?:nfc|permission)[A-Za-z0-9_.]*"),
}

def find_apks():
    for base, _, files in os.walk(ROOT):
        if any(h in base for h in NAME_HINTS):
            for f in files:
                if f.lower().endswith(".apk"):
                    yield os.path.join(base, f)

def apk_info(path):
    out = []
    try:
        from androguard.core.apk import APK
        a = APK(path)
        out.append(f"- 包名: `{a.get_package()}`  versionName `{a.get_androidversion_name()}` versionCode `{a.get_androidversion_code()}`")
        out.append(f"- minSdk `{a.get_min_sdk_version()}` targetSdk `{a.get_target_sdk_version()}`")
        mroot = a.get_android_manifest_xml()
        uid = mroot.attrib.get("{http://schemas.android.com/apk/res/android}sharedUserId") or "无"
        out.append(f"- sharedUserId: `{uid}`")
        certs = a.get_certificates()
        if certs:
            for c in certs[:1]:
                out.append(f"- 签名证书 SHA256: `{c.sha256_fingerprint}`")
        libs = [l for l in a.get_files() if l.startswith("lib/") and l.endswith(".so")]
        out.append(f"- 原生库({len(libs)}): " + ", ".join(os.path.basename(x) for x in libs[:20]))
    except Exception as e:
        out.append(f"- [androguard 解析失败: {e}]")
    try:
        z = zipfile.ZipFile(path)
        dex = b"".join(z.read(n) for n in z.namelist() if n.endswith(".dex"))
        out.append(f"- dex 总大小: {len(dex)/1e6:.1f} MB")
        for label, pat in PATTERNS.items():
            found = sorted(set(m.group(0).decode() for m in pat.finditer(dex)))
            out.append(f"- `{label}` 引用: {len(found)} 个" + (f"，示例: " + ", ".join(found[:6]) if found else ""))
        z.close()
    except Exception as e:
        out.append(f"- [dex 扫描失败: {e}]")
    return out

def main():
    apks = sorted(set(find_apks()))
    print("# warsaw 组件静态分析（自动生成）\n")
    print(f"扫描根目录: `{ROOT}`，APK 数量: {len(apks)}\n")
    if not apks:
        print("没有找到 APK。")
        return
    for p in apks:
        rel = os.path.relpath(p, ROOT)
        print(f"## `{rel}`  ({os.path.getsize(p)/1e6:.1f} MB)\n")
        print("\n".join(apk_info(p)))
        print()

if __name__ == "__main__":
    main()