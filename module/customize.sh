# ==========================================================
# Redmi MiPay on AOSP v0.6 (Athens-inspired) · 安装脚本
# 兼容 Magisk / KernelSU 的模块安装流程
# ==========================================================

ui_print "- Redmi MiPay on AOSP v0.6.0-athens-aosp-nfc-los24"
ui_print "- 国内版全栈：小米账号 + 云服务 + 云盘 + 相册同步 + 智能卡 + 钱包"
ui_print "- NFC：保留 AOSP com.android.nfc，NfcCompat 注册 mi_nfc；TSM 含 knownCerts/特征提供者补丁"

required="
system/system_ext/priv-app/NfcCompat/NfcCompat.apk
system/system_ext/priv-app/MITSMClient/MITSMClient.apk
system/system_ext/priv-app/MIUIXiaomiAccount/MIUIXiaomiAccount.apk
system/system_ext/priv-app/MIUICloudService/MIUICloudService.apk
system/system_ext/priv-app/MiuiGallery/MiuiGallery.apk
system/system_ext/app/MiDrive/MiDrive.apk
system/system_ext/app/MiuiSecurityCenterProxy/MiuiSecurityCenterProxy.apk
system/system_ext/app/MINextpay/MINextpay.apk
system/system_ext/app/UPTsmService/UPTsmService.apk
system/system_ext/app/MIpay/MIpay.apk
system/etc/sysconfig/config-xiaomi-cn-sync.xml
system/etc/default-permissions/default-permissions-com.miui.gallery.xml
system/system_ext/framework/com.nxp.nfc.jar
system/system_ext/framework/com.nxp.nfc.nq.jar
system/system_ext/framework/com.xiaomi.nfc.jar
system/system_ext/framework/miui-framework.jar
system/system_ext/framework/miuix.jar
system/system_ext/framework/micloud-sdk.jar
system/system_ext/etc/permissions/com.nxp.nfc.nq.xml
system/system_ext/etc/permissions/com.xiaomi.nfc.xml
system/system_ext/etc/permissions/micloud-sdk.xml
system/system_ext/etc/permissions/privapp-permissions-io.github.wumisc.minfc.xml
system/system_ext/etc/permissions/privapp-permissions-mitsmclient.xml
system/system_ext/etc/permissions/privapp-permissions-com.xiaomi.account.xml
system/system_ext/etc/permissions/privapp-permissions-com.miui.cloudservice.xml
system/system_ext/etc/permissions/privapp-permissions-com.miui.gallery.xml
system/system_ext/etc/permissions/privapp-permissions-com.miui.newmidrive.xml
system/framework/com.android.nfc_extras.jar
system/framework/miui-compat-fix.jar
system/etc/permissions/com.android.nfc_extras.xml
files/XiaomiPortLsposed.apk
files/MuyuMiCloudPerms.apk
"
missing=0
for f in $required; do
  [ -f "$MODPATH/$f" ] || { ui_print "! 缺少 $f"; missing=1; }
done
[ "$missing" = "0" ] && ui_print "- 核心 CN APK / NfcCompat / 共享库 / 权限 XML / LSPosed 0.6 均在位"

# 升级覆盖时清理 v0.5 的旧 NFC 栈与旧 Global 目录，避免同包名/重复 UID
rm -rf "$MODPATH/system/system_ext/priv-app/NQNfcNci" \
       "$MODPATH/system/system_ext/etc/permissions/privapp-permissions-nqnfcnci.xml" \
       "$MODPATH/nfc_libs" "$MODPATH/system/system_ext/lib64" \
       "$MODPATH/system/priv-app/NfcNci" "$MODPATH/system/app/NfcNci" \
       "$MODPATH/system/system_ext/app/NfcNci" "$MODPATH/system/system_ext/priv-app/NfcNci" \
       "$MODPATH/system/system_ext/priv-app/MIUIXiaomiAccountGlobal" \
       "$MODPATH/system/system_ext/priv-app/MIUICloudServiceGlobal"
# 防止旧版 APEX 替换残留的 .replace 标记
find "$MODPATH/system" -name '.replace' -delete 2>/dev/null

if [ -d /apex/com.android.nfcservices ] || [ -e /system/apex/com.android.nfcservices.apex ]; then
  ui_print "- 检测到 Android 17 NFC APEX：保留 AOSP NFC 不动，由 NfcCompat 提供 mi_nfc"
fi

for d in "$MODPATH/system" "$MODPATH/system/system_ext"; do
  [ -d "$d" ] && set_perm_recursive "$d" 0 0 0755 0644
done
[ -d "$MODPATH/files/empty" ] && set_perm "$MODPATH/files/empty" 0 0 0755
[ -f "$MODPATH/service.sh" ] && set_perm "$MODPATH/service.sh" 0 0 0755
[ -f "$MODPATH/post-fs-data.sh" ] && set_perm "$MODPATH/post-fs-data.sh" 0 0 0755

ui_print "- 刷入后操作（必须）："
ui_print "  1. 重启；首次开机 service.sh 会自动安装 LSPosed 0.6 兼容模块 APK"
ui_print "  2. 打开 LSPosed 管理器 → 启用「小米服务栈兼容模块」"
ui_print "     作用域勾选：com.xiaomi.account / com.miui.cloudservice / com.miui.gallery /"
ui_print "     com.miui.newmidrive / com.miui.tsmclient / com.mipay.wallet / com.miui.nextpay"
ui_print "  3. 再重启一次，查看日志 /data/adb/redmi-mipay-aosp-v04.log"
ui_print "     重点看：mi_nfc binder registered=1、pm path io.github.wumisc.minfc"
ui_print "  4. 先登录小米账号，再打开小米钱包/智能卡；首次开卡需联网与 CTA 自动同意"
ui_print "- 若之前装过 muyu_xiaomi_account 或其他 NFC/账号模块，请先卸载，避免 overlay 冲突"
ui_print "- KernelSU 用户：请勿对 com.android.nfc / io.github.wumisc.minfc / com.miui.tsmclient /"
ui_print "  com.mipay.wallet / com.miui.nextpay / com.unionpay.tsmservice.mi / com.xiaomi.account /"
ui_print "  com.miui.cloudservice / com.miui.gallery / com.miui.newmidrive 开启「卸载模块」"
ui_print "- 安装完成，重启生效；卸载模块重启即可回退"
