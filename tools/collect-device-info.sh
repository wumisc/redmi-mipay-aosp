#!/system/bin/sh
# ==========================================================
# 小米智能卡移植 · Phase 0 设备信息采集
# 在已 root 的红米 / 小米设备上运行（刷类原生之前或之后都可以，建议两边各跑一次）
#
# 用法（电脑 adb）：
#   adb push tools/collect-device-info.sh /data/local/tmp/
#   adb shell "su -c sh /data/local/tmp/collect-device-info.sh" > device-info.txt
# 用法（Termux）：
#   cp collect-device-info.sh /sdcard/ && su -c sh /sdcard/collect-device-info.sh > /sdcard/device-info.txt
# ==========================================================

sep() { echo; echo "===== $1 ====="; }

sep "设备属性"
for p in ro.product.model ro.product.device ro.product.name ro.product.marketname \
         ro.build.version.release ro.build.version.sdk ro.build.display.id \
         ro.board.platform ro.hardware ro.product.board \
         ro.miui.ui.version.name ro.mi.os.version.name ro.mi.os.version.incremental \
         ro.miui.region ro.miui.cust_variant ro.product.mod_device \
         ro.vendor.se.type ro.se.type ro.hardware.nfc \
         ro.boot.hwc ro.boot.hwlevel ro.boot.verifiedbootstate ro.boot.flash.locked; do
  v=$(getprop "$p" 2>/dev/null)
  [ -n "$v" ] && echo "$p=$v"
done

sep "NFC 芯片 / HAL / 固件"
ls -l /vendor/lib64/*nfc* /vendor/lib64/*stnfc* /vendor/lib64/*sn100* /vendor/lib64/*pn5* 2>/dev/null
ls -l /vendor/etc/libnfc*.conf /vendor/etc/*nfc*.conf 2>/dev/null
ls -l /vendor/app 2>/dev/null | grep -iE "mipay|tsm|ese|nfc"
ls -ld /vendor/firmware/*nfc* /vendor/firmware/*st21* 2>/dev/null

sep "安全元件 / TEE 设备节点"
ls -lZ /dev/nq* /dev/pn* /dev/st21* /dev/st54* /dev/ese* /dev/tee* /dev/trustzone* /dev/tz* 2>/dev/null

sep "关键包安装情况"
for p in com.android.nfc com.miui.tsmclient com.mipay.wallet com.miui.nextpay \
         com.unionpay.tsmservice.mi com.miui.securitycenter com.xiaomi.account \
         com.miui.tsmclient.global; do
  echo "--- $p"
  pm path "$p" 2>/dev/null || echo "未安装"
done

sep "com.android.nfc 详情"
dumpsys package com.android.nfc 2>/dev/null | grep -E "versionName|versionCode|sharedUser|pkgFlags|codePath|resourcePath|signatures|userId=|primaryCpuAbi" | head -30

sep "system_ext / product 里的 NFC 与钱包目录"
ls -ld /system/system_ext/app/*[Nn]fc* /system/system_ext/app/*TSM* /system/system_ext/app/*[Tt]sm* 2>/dev/null
ls -ld /product/app/*TSM* /product/app/*tsm* /product/app/*[Nn]ext* /product/app/*[Mm][Ii]pay* /product/app/*[Ww]allet* 2>/dev/null
ls -ld /system/app/*TSM* /system/app/*[Mm]ipay* /system/app/*NextPay* 2>/dev/null

sep "NFC / eSE 相关系统服务"
service list 2>/dev/null | grep -iE "nfc|ese|spay|tsm|secure_element"

sep "ROM 体系判断"
if ls /system/etc/permissions/*miui* /system_ext/etc/permissions/*miui* /product/etc/permissions/*miui* >/dev/null 2>&1; then
  echo "存在 miui 权限 xml（MIUI/HyperOS 系）"
else
  echo "未发现 miui 权限 xml（大概率 AOSP 类原生）"
fi
ls /system/framework/miui* /system_ext/framework/miui* /system/framework/miuix* 2>/dev/null || echo "未发现 miui framework jar"
[ -f /system/etc/permissions/org.simalliance.openmobileapi.xml ] && echo "有 OMAPI (org.simalliance.openmobileapi) 配置" || echo "无 OMAPI 配置"

sep "SELinux 与 root"
getenforce 2>/dev/null
echo "id: $(id 2>/dev/null)"
which magisk ksud apd 2>/dev/null

sep "类原生 AOSP 17 NFC 栈检查（PixelOS 目标）"
echo "--- pm path com.android.nfc"
pm path com.android.nfc 2>/dev/null || echo "未安装"
ls -ld /apex/com.android.nfcservices* 2>/dev/null || echo "无 com.android.nfcservices APEX"
ls -ld /system/priv-app/NfcNci /system_ext/priv-app/NfcNci /system/app/NfcNci /system_ext/app/NfcNci 2>/dev/null
echo "--- HAL / eSE 服务"
service list 2>/dev/null | grep -iE "nfc|secure_element|ese|nxp|eid" | head -30
ls -l /odm/etc/libnfc* /vendor/etc/libnfc* /system_ext/etc/permissions/*nfc* 2>/dev/null
echo "--- bootclasspath 是否含 miui-framework / miuix"
ls -l /system/etc/classpaths/bootclasspath.pb /system/etc/classpaths/systemserverclasspath.pb 2>/dev/null
grep -a -o "miui-framework.jar\|miuix.jar" /system/etc/classpaths/*.pb 2>/dev/null | sort -u || true

sep "已安装的小米相关包（简表）"
pm list packages 2>/dev/null | grep -iE "miui|xiaomi|mipay|tsmclient|unionpay|nextpay" | sort

echo
echo "===== 采集结束 ====="