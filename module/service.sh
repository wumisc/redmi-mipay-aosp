#!/system/bin/sh
# ==========================================================
# Redmi MiPay on AOSP v1.1.1 CN + Athens AOSP-NFC + 快捷刷卡 + HyperOS per-app identity · late_start service
# - 安装权限 APK / LSPosed 兼容模块 APK（首次）
# - 对国内版账号、云服务、相册、云盘、智能卡、钱包做权限补齐
# 全部幂等，失败不阻断开机
# ==========================================================

MODDIR=${0%/*}
LOG=/data/adb/redmi-mipay-aosp-v04.log
LSPOSED_PKG=io.github.wumisc.xiaomiport
LSPOSED_APK="$MODDIR/files/XiaomiPortLsposed.apk"
PERMS_APK="$MODDIR/files/MuyuMiCloudPerms.apk"

log() {
    echo "$(date '+%F %T') [service] $*" >> "$LOG" 2>/dev/null
}

pkg_installed() {
    [ -n "$(pm path "$1" 2>/dev/null | head -n 1)" ]
}

wait_pm() {
    # Some ROMs set sys.boot_completed while system_server is still busy finalizing
    # packages (binder returns "Failed transaction" for 1-3 minutes on this xaga).
    # Require three consecutive successful package-service responses spaced 5s apart.
    stable=0
    j=0
    while [ "$j" -lt 90 ]; do
        if [ -n "$(cmd package list packages -s android 2>/dev/null | grep '^package:android$')" ] && \
           cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME >/dev/null 2>&1; then
            stable=$((stable + 1))
            [ "$stable" -ge 3 ] && return 0
        else
            stable=0
        fi
        sleep 5
        j=$((j + 1))
    done
    return 1
}

install_retry() {
    apk="$1"; shift
    j=0
    while [ "$j" -lt 30 ]; do
        # Never redirect pm/cmd output into /data/adb: system_server gets the output FD
        # and binder returns "Failed transaction (2147483646)" on this KernelSU setup.
        if pm install -r --user 0 "$@" "$apk" >/dev/null 2>&1; then
            return 0
        fi
        sleep 3
        j=$((j + 1))
    done
    return 1
}

log "service begin"

# 等待开机完成（最多 90 秒）
i=0
while [ "$(getprop sys.boot_completed 2>/dev/null)" != "1" ] && [ "$i" -lt 45 ]; do
    sleep 2
    i=$((i + 1))
done
log "boot_completed=$(getprop sys.boot_completed 2>/dev/null) waited=$i"

# 0a) 国内网络/时间基础设施（v1.0）：类原生默认探测 gstatic / time.android.com 在国内易失败，
# 导致 Wi-Fi 误报“网络受限”和 NTP 同步慢。使用国内可达的 204 探测与阿里云 NTP，持久化在 SettingsProvider。
settings put global captive_portal_mode 1 >/dev/null 2>&1
settings put global captive_portal_use_https 1 >/dev/null 2>&1
settings put global captive_portal_http_url http://connectivitycheck.platform.hicloud.com/generate_204 >/dev/null 2>&1
settings put global captive_portal_https_url https://connectivitycheck.platform.hicloud.com/generate_204 >/dev/null 2>&1
settings put global captive_portal_fallback_url http://connectivitycheck.platform.hicloud.com/generate_204 >/dev/null 2>&1
settings put global captive_portal_other_fallback_urls http://wifi.vivo.com.cn/generate_204 >/dev/null 2>&1
settings put global captive_portal_detection_enabled 1 >/dev/null 2>&1
settings put global ntp_server ntp.aliyun.com >/dev/null 2>&1
# 相册云同步总开关（v0.8.1 验证：SyncUtil.isGalleryCloudSyncable 需要 sync_auto_setting=1）
settings put secure sync_auto_setting 1 >/dev/null 2>&1
log "network settings: captive_portal_mode=$(settings get global captive_portal_mode 2>/dev/null) use_https=$(settings get global captive_portal_use_https 2>/dev/null) ntp_server=$(settings get global ntp_server 2>/dev/null) sync_auto=$(settings get secure sync_auto_setting 2>/dev/null)"

# 0) 快捷刷卡（v0.9.0）：双击电源键 / 双击 Home 键 / 双击小白条
# - key_home_double_tap_action=1(MENU)：让 LineageOS 延迟 Home 单击以识别双击，
#   LSPosed system_server hook 会把双击 Home 的 MENU Action 改成拉起智能卡刷卡页。
# - 关闭系统自带的相机双击电源键与原生 wallet 双击电源键，避免和 LSPosed hook 抢占。
# - power_button_double_press=3（LAUNCH_TARGET_ACTIVITY，系统未配置目标 Activity，双击本身不动作）：
#   让 PhoneWindowManager 把电源键单击延后 multipress timeout(~300ms) 再休眠，
#   否则默认 double=0 时第一次按下抬起就立即灭屏，两次按下无法被 hook 连续捕获。
# 这些设置持久化在 SettingsProvider，重启后仍有效。
settings put system key_home_double_tap_action 1 >/dev/null 2>&1
settings put secure camera_double_tap_power_gesture_disabled 1 >/dev/null 2>&1
settings put secure double_tap_power_button_gesture_enabled 0 >/dev/null 2>&1
settings put global power_button_double_press 3 >/dev/null 2>&1
log "quick swipe settings: home_double_tap=$(settings get system key_home_double_tap_action 2>/dev/null) camera_disabled=$(settings get secure camera_double_tap_power_gesture_disabled 2>/dev/null) wallet_enabled=$(settings get secure double_tap_power_button_gesture_enabled 2>/dev/null) power_double=$(settings get global power_button_double_press 2>/dev/null)"

# boot_completed 置位瞬间 PackageManager 可能仍在忙（事务失败），直接进入 wait_pm 轮询：
# 连续 3 次成功（间隔 5s）才继续，既避免固定 45 秒等待拖慢开机，也不会在 system_server 忙时操作。
if wait_pm; then
    log "package service ready"
else
    log "WARN package service not ready after wait, continuing anyway"
fi

# 0b) 校验 KernelSU magic mount 已生效（post-fs-data 阶段看不到挂载，只能延后到这里检查）
mount_ok=0
mount_missing=0
for f in /system/framework/miui-compat-fix.jar \
         /system/system_ext/framework/com.nxp.nfc.jar \
         /system/system_ext/framework/com.xiaomi.nfc.jar \
         /system/system_ext/framework/micloud-sdk.jar \
         /system/system_ext/framework/miui-framework.jar \
         /system/system_ext/priv-app/NfcCompat/NfcCompat.apk \
         /system/system_ext/app/MIpay/lib/arm64/libmmkv.so \
         /system/app/SecureElement/SecureElement.apk; do
    if [ -f "$f" ]; then
        mount_ok=$((mount_ok + 1))
    else
        mount_missing=$((mount_missing + 1))
        log "WARN mount missing: $f"
    fi
done
log "module overlay files: ok=$mount_ok missing=$mount_missing"
if grep -q 'mipay-ovl' /proc/mounts 2>/dev/null; then
    log "WARN legacy tmpfs overlay still mounted (reboot required to drop old post-fs-data mount)"
else
    log "no legacy tmpfs overlay in /proc/mounts"
fi

# 0c) LSPosed 状态探针：system_server 未连接时所有 Xposed hook 都不会生效
if command -v lspctl >/dev/null 2>&1; then
    lsp_state=$(lspctl status 2>/dev/null | tr '\n' ';' | sed 's/;/; /g')
    log "lsposed status: ${lsp_state:-unavailable}"
else
    log "lsposed status: lspctl not found"
fi

# 1) 权限声明 APK（micloud-sdk / Mi Cloud 需要的 normal 权限）；已装则跳过
if [ -f "$PERMS_APK" ]; then
    if pkg_installed com.muyu.micloudperms; then
        log "MuyuMiCloudPerms already installed"
    else
        cp "$PERMS_APK" /data/local/tmp/muyu-micloudperms.apk 2>/dev/null
        chmod 644 /data/local/tmp/muyu-micloudperms.apk 2>/dev/null
        if install_retry /data/local/tmp/muyu-micloudperms.apk; then
            log "MuyuMiCloudPerms installed"
        else
            log "WARN MuyuMiCloudPerms install failed"
        fi
    fi
fi

# 2) LSPosed 兼容模块 APK：首次自动安装；之后用户在 LSPosed 管理器启用并勾选作用域
if [ -f "$LSPOSED_APK" ]; then
    cur_ver=$(dumpsys package "$LSPOSED_PKG" 2>/dev/null | grep -m1 'versionName=' | sed 's/.*versionName=//')
    if pkg_installed "$LSPOSED_PKG" && [ "$cur_ver" = "1.2" ]; then
        log "LSPosed module already installed: $LSPOSED_PKG version=$cur_ver"
    else
        cp "$LSPOSED_APK" /data/local/tmp/xiaomi-port-lsposed.apk 2>/dev/null
        chmod 644 /data/local/tmp/xiaomi-port-lsposed.apk 2>/dev/null
        # 先单次尝试覆盖安装，避免签名不一致时在 install_retry 里空转 90 秒
        if pm install -r --user 0 /data/local/tmp/xiaomi-port-lsposed.apk >/dev/null 2>&1; then
            log "LSPosed module installed/updated (prev=${cur_ver:-none}) -> 1.2, enable scope in LSPosed manager after reboot"
        else
            log "WARN direct update failed (prev=${cur_ver:-none}); uninstalling old module app and reinstalling 1.2"
            pm uninstall --user 0 "$LSPOSED_PKG" >/dev/null 2>&1
            if install_retry /data/local/tmp/xiaomi-port-lsposed.apk; then
                log "LSPosed module clean-reinstalled -> 1.2 (old signature mismatched or update blocked)"
            else
                log "WARN LSPosed module auto-install failed; install $LSPOSED_APK manually"
            fi
        fi
    fi
fi

# 3) 账号 / 云服务：按 muyu 模块做法用 --force-queryable 重装（仅在尚未 override 时执行）并授权
for pair in \
    "com.xiaomi.account:/system_ext/priv-app/MIUIXiaomiAccount/MIUIXiaomiAccount.apk" \
    "com.miui.cloudservice:/system_ext/priv-app/MIUICloudService/MIUICloudService.apk" \
    "com.miui.gallery:/system_ext/priv-app/MiuiGallery/MiuiGallery.apk" \
    "com.miui.newmidrive:/system_ext/app/MiDrive/MiDrive.apk"; do
    pkg=${pair%%:*}
    apk=${pair#*:}
    if pkg_installed "$pkg"; then
        if dumpsys package "$pkg" 2>/dev/null | grep -qE 'forceQueryable=true|forceQueryable=false \(override=true\)'; then
            log "already force-queryable: $pkg"
        elif [ -f "$apk" ]; then
            if install_retry "$apk" --force-queryable; then
                log "reinstalled --force-queryable: $pkg"
            else
                log "WARN install --force-queryable failed: $pkg"
            fi
        else
            log "WARN apk missing for $pkg: $apk"
        fi
    else
        log "WARN package not registered by PMS: $pkg"
    fi
done

# 账号 / 云服务 runtime 权限与后台白名单（对齐 muyu-xiaomi-account/service.sh）
for pkg in com.xiaomi.account com.miui.cloudservice; do
    if ! pkg_installed "$pkg"; then
        log "skip grants, package not installed: $pkg"
        continue
    fi
    for perm in \
        android.permission.GET_ACCOUNTS \
        android.permission.READ_PHONE_STATE \
        android.permission.POST_NOTIFICATIONS \
        android.permission.READ_CONTACTS \
        android.permission.WRITE_CONTACTS \
        android.permission.READ_CALL_LOG \
        android.permission.READ_SMS \
        android.permission.ACCESS_FINE_LOCATION \
        android.permission.ACCESS_COARSE_LOCATION \
        android.permission.CAMERA \
        android.permission.RECORD_AUDIO \
        android.permission.BLUETOOTH_CONNECT; do
        pm grant "$pkg" "$perm" >/dev/null 2>&1
    done
    appops set "$pkg" SYSTEM_ALERT_WINDOW allow >/dev/null 2>&1
    dumpsys deviceidle whitelist "+$pkg" >/dev/null 2>&1
    log "grants done: $pkg"
done

# 3b) 相册 / 小米云盘：媒体、存储、通知与全文件访问（用于相册云同步与云盘上传下载）
for pkg in com.miui.gallery com.miui.newmidrive; do
    if ! pkg_installed "$pkg"; then
        log "skip gallery/drive grants, package not installed: $pkg"
        continue
    fi
    for perm in \
        android.permission.READ_EXTERNAL_STORAGE \
        android.permission.WRITE_EXTERNAL_STORAGE \
        android.permission.READ_MEDIA_IMAGES \
        android.permission.READ_MEDIA_VIDEO \
        android.permission.READ_MEDIA_VISUAL_USER_SELECTED \
        android.permission.READ_MEDIA_AUDIO \
        android.permission.ACCESS_MEDIA_LOCATION \
        android.permission.POST_NOTIFICATIONS \
        android.permission.ACCESS_FINE_LOCATION \
        android.permission.ACCESS_COARSE_LOCATION \
        android.permission.READ_CONTACTS \
        android.permission.GET_ACCOUNTS; do
        pm grant "$pkg" "$perm" >/dev/null 2>&1
    done
    appops set "$pkg" MANAGE_EXTERNAL_STORAGE allow >/dev/null 2>&1
    appops set "$pkg" SYSTEM_ALERT_WINDOW allow >/dev/null 2>&1
    dumpsys deviceidle whitelist "+$pkg" >/dev/null 2>&1
    log "grants done: $pkg"
done

# 4) 智能卡 / 钱包 / 支付桥 runtime 权限（能授则授，不能授忽略）
for pkg in com.miui.tsmclient com.mipay.wallet com.miui.nextpay; do
    if ! pkg_installed "$pkg"; then
        log "skip grants, package not installed: $pkg"
        continue
    fi
    for perm in \
        android.permission.ACCESS_FINE_LOCATION \
        android.permission.ACCESS_COARSE_LOCATION \
        android.permission.READ_PHONE_STATE \
        android.permission.READ_PHONE_NUMBERS \
        android.permission.READ_CONTACTS \
        android.permission.GET_ACCOUNTS \
        android.permission.CAMERA \
        android.permission.POST_NOTIFICATIONS; do
        pm grant "$pkg" "$perm" >/dev/null 2>&1
    done
    appops set "$pkg" SYSTEM_ALERT_WINDOW allow >/dev/null 2>&1
    dumpsys deviceidle whitelist "+$pkg" >/dev/null 2>&1
    log "grants done: $pkg"
done

# 5) AOSP NFC + NfcCompat(mi_nfc) 状态与关键包路径
mi_ok=0
j=0
while [ "$j" -lt 15 ]; do
    if service list 2>/dev/null | grep -q 'mi_nfc'; then
        mi_ok=1
        break
    fi
    sleep 1
    j=$((j + 1))
done
log "mi_nfc binder registered=$mi_ok (waited=${j}s)"
if [ "$mi_ok" != "1" ]; then
    log "WARN mi_nfc missing; last NfcCompat/NFC logcat lines:"
    logcat -d -t 300 2>/dev/null | grep -iE 'WumiscMiNfcCompat|io.github.wumisc.minfc|NfcService|AndroidRuntime' | tail -n 35 >> "$LOG" 2>/dev/null
fi

for pkg in com.android.nfc io.github.wumisc.minfc com.miui.tsmclient com.mipay.wallet com.miui.nextpay \
           com.unionpay.tsmservice.mi com.xiaomi.account com.miui.cloudservice \
           com.miui.gallery com.miui.newmidrive "$LSPOSED_PKG"; do
    path=$(pm path "$pkg" 2>/dev/null | head -n 1)
    log "pm path $pkg -> ${path:-NOT_FOUND}"
done

log "service done"
exit 0