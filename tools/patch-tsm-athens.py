#!/usr/bin/env python3
"""Patch the CN Xiaomi TSM (MITSMClient 26.12.15.403.f) for the AOSP-NFC model.

Learned from and adapted to the CN 26.12 TSM client from Athens
(YuanHuakk/athens_manifest, device/xiaomi/athens/nfc/prepare_tsm.py, Apache-2.0):

1. Manifest: add android:knownCerts="<Xiaomi stock SHA-256>" and
   signature|privileged|knownSigner to the three TSM signature permissions, so the
   stock-signed wallet/Nextpay still receive the TSM permissions after TSM itself is
   re-signed with Lineage's nfc certificate.
2. TSMFeatureProvider.call(): allow the stock-signed com.mipay.wallet to query the
   "feature" provider even though its signature no longer equals the re-signed TSM.
   (Athens' exact signature check is kept; CN 26.12 has the same a()Z guard.)

Output is an unsigned APK; tools/prepare-los-v06.py aligns and signs it with nfc.pk8.
"""
from __future__ import annotations

import argparse
import copy
import re
import struct
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path
from zipfile import ZipFile

PERMISSIONS = {
    "com.miui.tsmclient.permission.CALL_PUBLIC_TSM_FEATURE_SERVICE",
    "com.miui.tsmclient.permission.CTA_CONFIRM",
    "com.miui.tsmclient.permission.TSM_GROUP",
}
XIAOMI_SIGNER = "C9009D01EBF9F5D0302BC71B2FE9AA9A47A432BBA17308A3111B75D7B2149025"
ANDROID_NS = "http://schemas.android.com/apk/res/android"
MANIFEST = "AndroidManifest.xml"
KNOWN_CERTS = 0x0101062A
PROTECTION_LEVEL = 0x01010009
NAME = 0x01010003
SHARED_UID = 0x0101000B
VERSION_CODE = 0x0101021B
TARGET_VERSION_CODE = 4366  # bump CN 26.12.15.403.f (4365) so PMS refreshes permission definitions on module upgrade
SIGNATURE_OR_SYSTEM = 3
SIGNATURE_PRIVILEGED_KNOWN_SIGNER = 0x08000012
STRING = 3
NO_STRING = 0xFFFFFFFF
CHUNK = struct.Struct("<HHI")
POOL = struct.Struct("<5I")
ELEMENT = struct.Struct("<II6H")
ATTRIBUTE = struct.Struct("<IIIHBBI")
JAR_SIGNATURE = re.compile(
    r"META-INF/(?:MANIFEST\.MF|[^/]+\.(?:SF|RSA|DSA|EC)|SIG-[^/]+)", re.I
)
FEATURE_PROVIDER = "com/miui/tsmclient/database/TSMFeatureProvider"
ROOT = Path(__file__).resolve().parent.parent
SMALI_DIR = ROOT / "tools/smali"
JAVA = Path("/home/user/tools/jdk/bin/java")


def patch_feature_provider(text: str) -> str:
    helper = "athensIsWalletFeatureCaller(Ljava/lang/String;)Z"
    if text.count(helper) == 2:
        return text
    method = re.compile(
        r"(?ms)^\.method public call\(Ljava/lang/String;Ljava/lang/String;"
        r"Landroid/os/Bundle;\)Landroid/os/Bundle;\n.*?^\.end method$"
    )
    match = method.search(text)
    if not match:
        raise ValueError("TSM feature provider call method is absent")
    guard = re.compile(
        rf"(?m)^    invoke-direct \{{p0\}}, L{FEATURE_PROVIDER};->a\(\)Z\n"
        r"(?:\s*\.line \d+\n)*\s*move-result p3\n"
        r"(?:\s*\.line \d+\n)*\s*if-nez p3, (?P<authorized>:cond_[0-9a-f]+)$"
    )

    def insert_wallet_check(found: re.Match[str]) -> str:
        return (
            found[0]
            + f"\n\n    invoke-direct {{p0, p1}}, L{FEATURE_PROVIDER};->{helper}\n"
            + "    move-result p3\n"
            + f"    if-nez p3, {found['authorized']}"
        )

    patched, count = guard.subn(insert_wallet_check, match[0])
    if count != 1:
        raise ValueError("Unexpected signature guard in the TSM feature provider")

    digest = "\n".join(
        f"        {int.from_bytes(bytes([byte]), signed=True):#x}t"
        for byte in bytes.fromhex(XIAOMI_SIGNER)
    )
    return text[: match.start()] + patched + text[match.end() :] + f"""

.method private {helper}
    .locals 5

    const/4 v0, 0x0
    const-string v1, "feature"
    invoke-virtual {{v1, p1}}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v1
    if-eqz v1, :denied

    :try_start
    invoke-virtual {{p0}}, Landroid/content/ContentProvider;->getCallingPackage()Ljava/lang/String;
    move-result-object v2
    const-string v1, "com.mipay.wallet"
    invoke-virtual {{v1, v2}}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v1
    if-eqz v1, :denied

    invoke-virtual {{p0}}, Landroid/content/ContentProvider;->getContext()Landroid/content/Context;
    move-result-object v1
    invoke-virtual {{v1}}, Landroid/content/Context;->getPackageManager()Landroid/content/pm/PackageManager;
    move-result-object v1
    const/16 v3, 0x20
    new-array v3, v3, [B
    fill-array-data v3, :wallet_signer
    const/4 v4, 0x1
    invoke-virtual {{v1, v2, v3, v4}}, Landroid/content/pm/PackageManager;->hasSigningCertificate(Ljava/lang/String;[BI)Z
    move-result v0
    :try_end
    .catch Ljava/lang/RuntimeException; {{:try_start .. :try_end}} :denied

    :denied
    return v0

    :wallet_signer
    .array-data 1
{digest}
    .end array-data
.end method
"""


DEVICE_INFO = "com/miui/tsmclient/mitsmsdk/DeviceInfoImpl"


def patch_device_info(smali_dir: Path) -> None:
    """Make DeviceInfoImpl.getDeviceModel() report the real device (xaga), not Build.PRODUCT."""
    target = smali_dir / f"{DEVICE_INFO}.smali"
    if not target.exists():
        raise FileNotFoundError(f"DeviceInfoImpl smali missing: {target}")
    text = target.read_text()
    if "const-string p0, \"xaga\"" in text:
        return
    method = re.compile(
        r"(?ms)^\.method public getDeviceModel\(\)Ljava/lang/String;\n.*?^\.end method$"
    )
    replacement = (
        ".method public getDeviceModel()Ljava/lang/String;\n"
        "    .locals 1\n\n"
        "    const-string v0, \"xaga\"\n\n"
        "    return-object v0\n"
        ".end method"
    )
    patched, count = method.subn(lambda _m: replacement, text)
    if count != 1:
        raise ValueError(f"Unexpected DeviceInfoImpl.getDeviceModel count: {count}")
    target.write_text(patched)


def chunks(xml: bytes) -> Iterator[tuple[int, int, bytes]]:
    offset = CHUNK.size
    while offset < len(xml):
        kind, header_size, size = CHUNK.unpack_from(xml, offset)
        if not CHUNK.size <= header_size <= size <= len(xml) - offset:
            raise ValueError("Invalid binary manifest chunk")
        yield kind, header_size, xml[offset : offset + size]
        offset += size


def read_string_pool(chunk: bytes) -> tuple[list[str], int]:
    count, styles, flags, start, style_start = POOL.unpack_from(chunk, CHUNK.size)
    if styles or flags or style_start or start != CHUNK.size + POOL.size + 4 * count:
        raise ValueError("Expected the stock TSM UTF-16 manifest string pool")
    strings = []
    for index in range(count):
        offset_entry = CHUNK.size + POOL.size + 4 * index
        offset = start + struct.unpack_from("<I", chunk, offset_entry)[0]
        length = struct.unpack_from("<H", chunk, offset)[0]
        if length >= 0x8000:
            raise ValueError("Unexpected long TSM manifest string")
        end = offset + 2 + 2 * length
        if chunk[end : end + 2] != b"\0\0":
            raise ValueError("Invalid TSM manifest string")
        strings.append(chunk[offset + 2 : end].decode("utf-16le"))
    return strings, start


def append_strings(chunk: bytes, count: int, start: int, *strings: str) -> bytes:
    offsets = bytearray(chunk[CHUNK.size + POOL.size : start])
    encoded = bytearray(chunk[start:])
    for value in strings:
        utf16 = value.encode("utf-16le")
        offsets += struct.pack("<I", len(encoded))
        encoded += struct.pack("<H", len(utf16) // 2) + utf16 + b"\0\0"
    encoded += b"\0" * (-len(encoded) % 4)
    header_size = CHUNK.size + POOL.size
    start = header_size + len(offsets)
    return (
        CHUNK.pack(1, header_size, start + len(encoded))
        + POOL.pack(count + len(strings), 0, 0, start, 0)
        + offsets
        + encoded
    )


def patch_manifest(xml: bytes) -> bytes:
    if CHUNK.unpack_from(xml) != (3, CHUNK.size, len(xml)):
        raise ValueError("Not an Android binary XML manifest")
    nodes = list(chunks(xml))
    if (
        len(nodes) < 3
        or nodes[0][:2] != (1, CHUNK.size + POOL.size)
        or nodes[1][:2] != (0x180, CHUNK.size)
    ):
        raise ValueError("Unexpected TSM manifest layout")
    pool = nodes[0][2]
    strings, start = read_string_pool(pool)
    resource_ids = [
        resource_id
        for (resource_id,) in struct.iter_unpack("<I", nodes[1][2][CHUNK.size :])
    ]
    if len(resource_ids) > len(strings):
        raise ValueError("Invalid TSM manifest resource map")

    def resource_id(index: int) -> int:
        return resource_ids[index] if index < len(resource_ids) else 0

    package_checked = False
    seen = set()
    changes = {}
    manifest_patch = None
    manifest_index = None
    for index, (kind, header, node) in enumerate(nodes[2:], start=2):
        if kind != 0x102:
            continue
        element = ELEMENT.unpack_from(node, header)
        _, name, attr_start, attr_size, count, _, _, _ = element
        tag = strings[name]
        if tag not in {"manifest", "permission"}:
            continue
        attr_start += header
        if attr_size != ATTRIBUTE.size or attr_start + count * attr_size != len(node):
            raise ValueError(f"Unexpected attributes in the TSM {tag} element")
        attrs = [
            ATTRIBUTE.unpack_from(node, attr_start + i * attr_size) for i in range(count)
        ]
        by_id = {resource_id(attr[1]): i for i, attr in enumerate(attrs)}
        if tag == "manifest":
            package = next(
                (attr for attr in attrs if strings[attr[1]] == "package"), None
            )
            if (
                package is None
                or package[-2] != STRING
                or strings[package[-1]] != "com.miui.tsmclient"
            ):
                raise ValueError("Expected com.miui.tsmclient")
            shared_uid = attrs[by_id[SHARED_UID]]
            if shared_uid[-2] != STRING or strings[shared_uid[-1]] != "android.uid.nfc":
                raise ValueError("The TSM shared NFC UID is absent")
            version_index = by_id[VERSION_CODE]
            version_attr = attrs[version_index]
            if version_attr[-2] != 0x10 or not (0 < version_attr[-1] <= TARGET_VERSION_CODE):
                raise ValueError("Unexpected TSM manifest versionCode")
            manifest_patch = (header, attr_start + version_index * attr_size, version_attr[-1])
            manifest_index = index
            package_checked = True
            continue

        permission = attrs[by_id[NAME]]
        if permission[-2] != STRING or strings[permission[-1]] not in PERMISSIONS:
            continue
        name = strings[permission[-1]]
        if name in seen:
            raise ValueError(f"Duplicate permission: {name}")
        seen.add(name)
        protection_offset = attr_start + by_id[PROTECTION_LEVEL] * attr_size
        protection = attrs[by_id[PROTECTION_LEVEL]]
        if protection[-2] != 0x11 or protection[2] != NO_STRING:
            raise ValueError(f"Unexpected protection level encoding for {name}")
        known_cert_index = by_id.get(KNOWN_CERTS)
        if known_cert_index is not None:
            cert = attrs[known_cert_index]
            if (
                protection[-1] != SIGNATURE_PRIVILEGED_KNOWN_SIGNER
                or cert[-2] != STRING
                or strings[cert[-1]] != XIAOMI_SIGNER
            ):
                raise ValueError(f"Unexpected known signer already set for {name}")
            continue
        if protection[-1] != SIGNATURE_OR_SYSTEM:
            raise ValueError(f"Unexpected protection level for {name}")
        changes[index] = (header, count, protection_offset)

    if (
        not package_checked
        or seen != PERMISSIONS
        or len(changes) not in {0, len(PERMISSIONS)}
    ):
        raise ValueError("TSM manifest did not match the expected permission set")
    if not changes:
        return xml
    if KNOWN_CERTS in resource_ids:
        raise ValueError("TSM manifest already includes the knownCerts resource ID")

    attr_index = len(strings)
    signer_index = attr_index + 1
    resource_ids.extend([0] * (attr_index - len(resource_ids)))
    resource_ids.append(KNOWN_CERTS)
    mapped = struct.pack(f"<{len(resource_ids)}I", *resource_ids)
    result = bytearray(xml[:CHUNK.size])
    result += append_strings(pool, len(strings), start, "knownCerts", XIAOMI_SIGNER)
    result += CHUNK.pack(0x180, CHUNK.size, CHUNK.size + len(mapped)) + mapped
    known_cert = ATTRIBUTE.pack(
        strings.index(ANDROID_NS), attr_index, signer_index, 8, 0, STRING, signer_index
    )
    for index, (_, header, node) in enumerate(nodes[2:], start=2):
        if index == manifest_index and manifest_patch is not None:
            _, offset, old_version = manifest_patch
            patched = bytearray(node)
            if old_version < TARGET_VERSION_CODE:
                struct.pack_into("<I", patched, offset + 16, TARGET_VERSION_CODE)
            result += patched
            continue
        if index not in changes:
            result += node
            continue
        header, count, protection_offset = changes[index]
        patched = bytearray(node) + known_cert
        struct.pack_into("<I", patched, 4, len(patched))
        struct.pack_into("<H", patched, header + 12, count + 1)
        struct.pack_into(
            "<I", patched, protection_offset + 16, SIGNATURE_PRIVILEGED_KNOWN_SIGNER
        )
        result += patched
    struct.pack_into("<I", result, 4, len(result))
    return bytes(result)


def patch_apk(source: Path, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(source) as original, tempfile.TemporaryDirectory(prefix="tsm-cn-") as tmp:
        work = Path(tmp)
        dex_name = "classes.dex"
        source_dex = work / dex_name
        source_dex.write_bytes(original.read(dex_name))
        classes = work / "smali"
        subprocess.run(
            [str(JAVA), "-cp", f"{SMALI_DIR}/*", "com.android.tools.smali.baksmali.Main",
             "disassemble", "--jobs", "4", "-o", str(classes), str(source_dex)],
            check=True,
        )
        target = classes / f"{FEATURE_PROVIDER}.smali"
        before = target.read_text()
        after = patch_feature_provider(before)
        if after != before:
            target.write_text(after)
        patch_device_info(classes)
        assembled = work / "patched-classes.dex"
        subprocess.run(
            [str(JAVA), "-cp", f"{SMALI_DIR}/*", "com.android.tools.smali.smali.Main",
             "assemble", "--api", "29", "--jobs", "4", "-o", str(assembled), str(classes)],
            check=True,
        )
        patched_dex = assembled.read_bytes()

        replacements = {
            dex_name: patched_dex,
            MANIFEST: patch_manifest(original.read(MANIFEST)),
        }
        with ZipFile(output, "w") as rewritten:
            rewritten.comment = original.comment
            for entry in original.infolist():
                if JAR_SIGNATURE.fullmatch(entry.filename):
                    continue
                data = replacements.get(entry.filename, original.read(entry))
                rewritten.writestr(copy.copy(entry), data)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("stock_apk", type=Path)
    parser.add_argument("output_unsigned_apk", type=Path)
    args = parser.parse_args()
    patch_apk(args.stock_apk, args.output_unsigned_apk)
    print(f"[tsm] patched (unsigned) -> {args.output_unsigned_apk}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
