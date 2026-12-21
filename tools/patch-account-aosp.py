#!/usr/bin/env python3
"""Patch CN XiaomiAccount APK for AOSP: remove direct calls to MIUI-only Intent.getMiuiFlags()."""
from __future__ import annotations

import argparse
import copy
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent.parent
SMALI_DIR = ROOT / "tools/smali"
JAVA = Path("/home/user/tools/jdk/bin/java")

def patch_smali_dir(classes: Path) -> bool:
    changed = False
    target = classes / "q6/p0.smali"
    if target.exists():
        text = target.read_text()
        method = re.compile(
            r"(?ms)^\.method public static a\(Landroid/content/Intent;\)I\n.*?^\.end method$"
        )
        replacement = (
            ".method public static a(Landroid/content/Intent;)I\n"
            "    .registers 1\n\n"
            "    const/4 p0, 0x0\n\n"
            "    return p0\n"
            ".end method"
        )
        patched, count = method.subn(lambda _m: replacement, text)
        if count != 1:
            raise ValueError(f"unexpected q6/p0.a method count: {count}")
        if patched != text:
            target.write_text(patched)
            changed = True
    # Safety net: any remaining direct Intent MIUI flag calls in other classes
    for smali in classes.rglob("*.smali"):
        if smali == target:
            continue
        text = smali.read_text()
        if "Landroid/content/Intent;->getMiuiFlags()I" in text:
            print(f"[account] WARN direct getMiuiFlags remains in {smali.relative_to(classes)}")
    return changed

def patch_apk(source: Path, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(source) as original, tempfile.TemporaryDirectory(prefix="account-aosp-") as tmp:
        work = Path(tmp)
        replacements = {}
        for dex_name in ("classes.dex",):
            source_dex = work / dex_name
            source_dex.write_bytes(original.read(dex_name))
            classes = work / (dex_name + "-smali")
            subprocess.run(
                [str(JAVA), "-cp", f"{SMALI_DIR}/*", "com.android.tools.smali.baksmali.Main",
                 "disassemble", "--jobs", "4", "-o", str(classes), str(source_dex)],
                check=True,
            )
            if patch_smali_dir(classes):
                out_dex = work / (dex_name + ".patched")
                subprocess.run(
                    [str(JAVA), "-cp", f"{SMALI_DIR}/*", "com.android.tools.smali.smali.Main",
                     "assemble", "--api", "29", "--jobs", "4", "-o", str(out_dex), str(classes)],
                    check=True,
                )
                replacements[dex_name] = out_dex.read_bytes()
        with ZipFile(output, "w") as rewritten:
            rewritten.comment = original.comment
            for entry in original.infolist():
                if re.fullmatch(r"META-INF/(?:MANIFEST\.MF|[^/]+\.(?:SF|RSA|DSA|EC)|SIG-[^/]+)", entry.filename, re.I):
                    continue
                data = replacements.get(entry.filename, original.read(entry.filename))
                rewritten.writestr(copy.copy(entry), data)

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("stock_apk", type=Path)
    parser.add_argument("output_unsigned_apk", type=Path)
    args = parser.parse_args()
    patch_apk(args.stock_apk, args.output_unsigned_apk)
    print(f"[account] patched (unsigned) -> {args.output_unsigned_apk}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
