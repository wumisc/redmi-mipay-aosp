#!/usr/bin/env bash
# ==========================================================
# 在已刷 LineageOS 24 的 warsaw 真机上采集 NFC/eSE/小米智能卡 诊断信息
# 用法（电脑上）：bash tools/collect-los-nfc-logs.sh
# 输出：logs/los-nfc-diag-YYYYmmdd-HHMMSS.txt（同时保存在手机 /sdcard/Download/）
# 前置：adb 已装、USB 调试已开、手机已授予 shell root（KernelSU）
# ==========================================================
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
STAMP="$(date +%Y%m%d-%H%M%S)"
OUT="$ROOT/logs/los-nfc-diag-$STAMP.txt"
mkdir -p "$ROOT/logs"

if ! command -v adb >/dev/null 2>&1; then
  echo "找不到 adb"; exit 1
fi

adb wait-for-device >/dev/null
echo "== 设备：$(adb shell getprop ro.product.device | tr -d '\r')  $(adb shell getprop ro.lineage.version | tr -d '\r')"

{
  echo "### LOS NFC/eSE DIAG $STAMP"
  echo
  echo "## 1. 系统身份"
  adb shell 'getprop ro.lineage.version; getprop ro.lineage.device; getprop ro.build.version.release; getprop ro.build.version.sdk; getprop ro.build.fingerprint; getprop ro.boot.verifiedbootstate; getprop ro.debuggable; getprop ro.build.type'
  echo
  echo "## 2. NFC APK 实际路径与签名"
  adb shell 'pm path com.android.nfc; pm path com.miui.tsmclient; pm path com.mipay.wallet; pm path com.miui.nextpay; pm path com.unionpay.tsmservice.mi' || true
  adb shell 'dumpsys package com.android.nfc | grep -E "codePath=|versionName=|sharedUserId=|signatures=|userId=|pkgFlags=|enabled=" | head -30' || true
  adb shell 'dumpsys package com.miui.tsmclient | grep -E "codePath=|versionName=|sharedUserId=|signatures=|userId=|pkgFlags=|enabled=" | head -30' || true
  echo
  echo "## 3. NFC/eSE HAL 服务"
  adb shell 'service list | grep -Ei "nfc|secure_element|nxpnfc|eSE"' || true
  adb shell 'ps -A | grep -Ei "nfc|secure_element|tsmclient"' || true
  echo
  echo "## 4. 属性"
  adb shell 'getprop | grep -Ei "ro\.(vendor\.)?se\.type|ro\.miui\.|nfc|secure_element" | head -80' || true
  echo
  echo "## 5. dumpsys nfc"
  adb shell 'su -c "dumpsys nfc" 2>/dev/null' | head -220 || adb shell 'dumpsys nfc' | head -220 || true
  echo
  echo "## 6. 最近 NFC / TSM / 崩溃 / AVC 日志"
  adb shell 'logcat -d -b all 2>/dev/null' | grep -Ei 'NfcService|NQNfc|libnfc|nfc.*(error|fatal|fail)|NoClassDefFound|ClassNotFound|AndroidRuntime|com\.miui\.tsmclient|com\.android\.nfc|avc:.*denied.*(nfc|secure_element)|MiPayAospPort' | tail -300 || true
  echo
  echo "## 7. 模块状态"
  adb shell 'su -c "ls -la /data/adb/modules/redmi-mipay-aosp-poc 2>/dev/null; getprop | grep -i ksu; ls /data/adb/ksu 2>/dev/null" ' || true
  echo
  echo "## 8. 模块挂载是否生效（抽查）"
  adb shell 'ls -la /system_ext/priv-app/NQNfcNci /system_ext/priv-app/MITSMClient /system_ext/framework/com.xiaomi.nfc.jar 2>&1; ls -la /system/priv-app/NfcNci 2>&1 | head -5; ls -la /system_ext/priv-app/NfcNci 2>&1 | head -5' || true
} > "$OUT" 2>&1

adb shell "mkdir -p /sdcard/Download && cat > /sdcard/Download/$(basename "$OUT")" < "$OUT" || true
echo "诊断已保存：$OUT"
echo "关键看点："
echo "  - pm path com.android.nfc 是否指向 /system_ext/priv-app/NQNfcNci/NQNfcNci.apk（若 /apex 则是 nfcservices APEX，需要换方案）"
echo "  - service list 是否有 android.hardware.nfc.INfc/default、android.hardware.secure_element.ISecureElement/eSE1"
echo "  - logcat 是否有 NoClassDefFoundError（miui/miuix）或 avc denied"