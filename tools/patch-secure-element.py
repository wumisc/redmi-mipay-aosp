#!/usr/bin/env python3
"""Patch AOSP SecureElement.apk so OMAPI access control uses fullaccess (Athens-style SE bypass).

The xaga eSE ARA-M applet is provisioned for stock Xiaomi signing certificates. Ported CN
packages are re-signed, so SecureElementService denies their basic-channel APDUs with
"SecureElement-AccessControlEnforcer: no APDU access allowed!". Force mFullAccess=true while
disabling ARA/ARF in AccessControlEnforcer.readSecurityProfile().

The patched APK is signed with the AOSP platform test key (matches the original system APK
certificate c8a2e9bc...), keeping com.android.se / android.uid.se signature compatibility.
"""
from __future__ import annotations

import argparse
import copy
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent.parent
SMALI_DIR = ROOT / "tools/smali"
JAVA = Path("/home/user/tools/jdk/bin/java")

TARGET = "com/android/se/security/AccessControlEnforcer.smali"
NEW_METHOD = """.method private readSecurityProfile()V
    .registers 2

    # AOSP port: eSE ARA-M is bound to stock Xiaomi certs; grant full SE access.
    const/4 v0, 0x0
    iput-boolean v0, p0, Lcom/android/se/security/AccessControlEnforcer;->mUseArf:Z
    iput-boolean v0, p0, Lcom/android/se/security/AccessControlEnforcer;->mUseAra:Z
    const/4 v0, 0x1
    iput-boolean v0, p0, Lcom/android/se/security/AccessControlEnforcer;->mFullAccess:Z
    return-void
.end method"""


def patch_apk(stock_apk: Path, output_unsigned_apk: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="se-aosp-") as td:
        work = Path(td)
        with ZipFile(stock_apk) as z:
            z.extract("classes.dex", work)
        classes = work / "smali"
        subprocess.run(
            [str(JAVA), "-cp", f"{SMALI_DIR}/*", "com.android.tools.smali.baksmali.Main",
             "disassemble", "--jobs", "4", "-o", str(classes), str(work / "classes.dex")],
            check=True,
        )
        smali = classes / TARGET
        text = smali.read_text()
        patched, count = re.subn(
            r"\.method private readSecurityProfile\(\)V.*?\.end method",
            lambda _m: NEW_METHOD, text, count=1, flags=re.S)
        if count != 1:
            raise ValueError(f"readSecurityProfile method count: {count}")
        smali.write_text(patched)
        out_dex = work / "classes.dex.patched"
        subprocess.run(
            [str(JAVA), "-cp", f"{SMALI_DIR}/*", "com.android.tools.smali.smali.Main",
             "assemble", "--api", "29", "--jobs", "4", "-o", str(out_dex), str(classes)],
            check=True,
        )
        with ZipFile(stock_apk) as original, ZipFile(output_unsigned_apk, "w") as rewritten:
            for entry in original.infolist():
                if re.fullmatch(r"META-INF/(?:MANIFEST\.MF|[^/]+\.(?:SF|RSA|DSA|EC)|SIG-[^/]+)", entry.filename, re.I):
                    continue
                data = out_dex.read_bytes() if entry.filename == "classes.dex" else original.read(entry.filename)
                rewritten.writestr(copy.copy(entry), data)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("stock_apk", type=Path)
    parser.add_argument("output_unsigned_apk", type=Path)
    args = parser.parse_args()
    patch_apk(args.stock_apk, args.output_unsigned_apk)
    print(f"[se] patched (unsigned) -> {args.output_unsigned_apk}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
