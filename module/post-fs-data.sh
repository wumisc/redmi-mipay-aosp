#!/system/bin/sh
# ==========================================================
# Redmi MiPay on AOSP v0.6 (Athens-inspired) · post-fs-data
# - resetprop 伪装 eSE / CN 区域 / HyperOS 身份属性
# - overlay 挂载 system_ext（框架 / 权限 / priv-app / app）
# - 保留 AOSP NFC + NfcNciApex；由 NfcCompat 在 nfc UID 注册 mi_nfc
# - 不再替换 NFC APEX、不再注入 NQNfcNci、不再隐藏 AOSP NfcNci
# 所有失败都只记录日志，不阻断开机
# ==========================================================

MODDIR=${0%/*}
LOG=/data/adb/redmi-mipay-aosp-v04.log
# 部分内核 (如 5.10 MediaTek) 的 overlayfs 不支持 f2fs lower/upper，
# 导致 KernelSU 自带 magic mount 失败；此时用 tmpfs 中转目录做只读 overlay 兜底。
STAGE=/data/local/tmp/.mipay-ovl

log() {
    echo "$(date '+%F %T') $*" >> "$LOG" 2>/dev/null
}

log "post-fs-data begin (v0.8.1 AOSP-NFC + mi_nfc + compat-lib + SE fullaccess)"

# 0) 属性伪装（Magisk 也会应用 system.prop；这里负责 KernelSU / 早期时机）
try_resetprop() {
    key="$1"; val="$2"
    cur="$(getprop "$key" 2>/dev/null)"
    [ "$cur" = "$val" ] && return 0
    if command -v resetprop >/dev/null 2>&1; then
        resetprop "$key" "$val" 2>/dev/null && return 0
        resetprop -n "$key" "$val" 2>/dev/null && return 0
    fi
    return 1
}

# eSE / HCE / UICC 能力声明
try_resetprop ro.vendor.se.type "HCE,UICC,eSE"
try_resetprop ro.se.type "eSE,HCE,UICC"
# 小米智能卡 / 账号使用的 HyperOS 版本身份（xaga 国行）
try_resetprop ro.mi.os.version.incremental "OS4.0.11.0.XHPCNXM"
try_resetprop ro.mi.os.version.name "OS4.0.11.0.XHPCNXM"
try_resetprop ro.mi.os.version.code "4"
try_resetprop ro.miui.ui.version.name "OS4"
try_resetprop ro.miui.ui.version.code "4"
try_resetprop ro.miui.region "CN"
try_resetprop ro.miui.cust_variant "cn"
try_resetprop ro.miui.build.region "cn"
try_resetprop ro.product.mod_device "xaga"

# 清理 v0.4.x 遗留的 Global 账号/云服务目录（防止 Hybrid Mount 同时挂出同包名两份 APK）
if [ -f "$MODDIR/system/system_ext/priv-app/MIUIXiaomiAccount/MIUIXiaomiAccount.apk" ]; then
    rm -rf "$MODDIR/system/system_ext/priv-app/MIUIXiaomiAccountGlobal" 2>/dev/null
fi
if [ -f "$MODDIR/system/system_ext/priv-app/MIUICloudService/MIUICloudService.apk" ]; then
    rm -rf "$MODDIR/system/system_ext/priv-app/MIUICloudServiceGlobal" 2>/dev/null
fi
# 清理 v0.5 的 NQNfcNci 运行时残留（升级覆盖时尤其重要；不要动系统 AOSP NFC）
rm -rf "$MODDIR/system/system_ext/priv-app/NQNfcNci" "$MODDIR/nfc_libs" 2>/dev/null
rm -rf "$MODDIR/system/system_ext/lib64" 2>/dev/null
# v0.5 曾 bind 替换 NfcNciApex，PMS 解析缓存可能仍记着 NQNfcNci；升级回 AOSP NFC 时清掉这些缓存
CACHE_RM=$(rm -f /data/system/package_cache/*/NQNfcNci* /data/system/package_cache/*/NfcNciApex* /data/system/package_cache/*/com.android.nfcservices* 2>/dev/null; echo $?)
log "cleared stale NFC package_cache entries (rc=$CACHE_RM)"

# 统一 SELinux label，避免 bind/overlay 后被 nfc / priv_app 拒绝读取
chcon -R u:object_r:system_file:s0 "$MODDIR/system" 2>/dev/null
[ -f "$MODDIR/system/etc/selinux/plat_service_contexts" ] && \
    chcon u:object_r:service_contexts_file:s0 "$MODDIR/system/etc/selinux/plat_service_contexts" 2>/dev/null

# tmpfs 中转 + overlay 挂载（lowerdir 可以是多个，以冒号分隔）
# 注意：overlay 合并后根目录的 SELinux 标签取自 upperdir 根目录。
# upperdir 如果留在 tmpfs 默认标签 (u:object_r:tmpfs:s0)，/system/framework 等
# 系统目录就会变成 tmpfs 标签，zygote/system_server 无法读取，直接无限重启。
# 因此挂载前必须给 upperdir 设成与目标目录一致的标签，挂载后再校验并确认
# 目标原有的系统文件仍可见；任何一项不满足立即 umount 回滚，避免变砖。
mount_overlay_tmpfs() {
    name="$1"; lower="$2"; target="$3"; want_ctx="$4"; probe="$5"
    [ -d "$target" ] || return 1
    [ -L "$target" ] && return 1
    upper="$STAGE/overlay/$name/upper"
    work="$STAGE/overlay/$name/work"
    rm -rf "$upper" "$work" 2>/dev/null
    mkdir -p "$upper" "$work" 2>/dev/null
    chmod 755 "$upper" "$work" 2>/dev/null
    chcon -R "$want_ctx" "$upper" 2>/dev/null
    if ! mount -t overlay overlay \
        -o "lowerdir=$lower:$target,upperdir=$upper,workdir=$work" \
        "$target" 2>>"$LOG"; then
        log "WARN tmpfs overlay failed: $target"
        return 1
    fi

    got_ctx=$(ls -Zd "$target" 2>/dev/null | awk '{print $1}')
    if [ "$got_ctx" != "$want_ctx" ]; then
        log "WARN overlay label mismatch on $target: got=$got_ctx want=$want_ctx; rolling back"
        umount "$target" 2>/dev/null
        return 1
    fi
    if [ -n "$probe" ] && [ ! -e "$target/$probe" ]; then
        log "WARN overlay lost stock file $target/$probe; rolling back"
        umount "$target" 2>/dev/null
        return 1
    fi
    if ! ls "$target" >/dev/null 2>&1; then
        log "WARN overlay unreadable: $target; rolling back"
        umount "$target" 2>/dev/null
        return 1
    fi
    log "tmpfs overlay ok: $target ($got_ctx)"
    return 0
}

prepare_stage() {
    [ -d "$STAGE/lower" ] && return 0
    mkdir -p "$STAGE" 2>/dev/null
    mount -t tmpfs tmpfs "$STAGE" 2>>"$LOG" || return 1
    mkdir -p "$STAGE/lower/system_ext" "$STAGE/overlay" 2>/dev/null
    SYS_EXT_SRC="$MODDIR/system/system_ext"
    [ -d "$MODDIR/system_ext" ] && SYS_EXT_SRC="$MODDIR/system_ext"
    cp -rf "$SYS_EXT_SRC/." "$STAGE/lower/system_ext/" 2>>"$LOG"
    if [ -d "$MODDIR/system/framework" ]; then
        mkdir -p "$STAGE/lower/system_framework" 2>/dev/null
        cp -rf "$MODDIR/system/framework/." "$STAGE/lower/system_framework/" 2>>"$LOG"
    fi
    if [ -d "$MODDIR/system/app/SecureElement" ]; then
        mkdir -p "$STAGE/lower/system_app_se" 2>/dev/null
        cp -rf "$MODDIR/system/app/SecureElement/." "$STAGE/lower/system_app_se/" 2>>"$LOG"
    fi
    if [ -d "$MODDIR/system/etc/permissions" ]; then
        mkdir -p "$STAGE/lower/system_etc_permissions" 2>/dev/null
        cp -rf "$MODDIR/system/etc/permissions/." "$STAGE/lower/system_etc_permissions/" 2>>"$LOG"
    fi
    if [ -d "$MODDIR/system/etc/selinux" ]; then
        mkdir -p "$STAGE/lower/system_etc_selinux" 2>/dev/null
        cp -rf "$MODDIR/system/etc/selinux/." "$STAGE/lower/system_etc_selinux/" 2>>"$LOG"
    fi
    if [ -d "$MODDIR/system/etc/sysconfig" ]; then
        mkdir -p "$STAGE/lower/system_etc_sysconfig" 2>/dev/null
        cp -rf "$MODDIR/system/etc/sysconfig/." "$STAGE/lower/system_etc_sysconfig/" 2>>"$LOG"
    fi
    if [ -d "$MODDIR/system/etc/default-permissions" ]; then
        mkdir -p "$STAGE/lower/system_etc_default_permissions" 2>/dev/null
        cp -rf "$MODDIR/system/etc/default-permissions/." "$STAGE/lower/system_etc_default_permissions/" 2>>"$LOG"
    fi
    chcon -R u:object_r:system_file:s0 "$STAGE/lower" 2>/dev/null
    [ -f "$STAGE/lower/system_etc_selinux/plat_service_contexts" ] && \
        chcon u:object_r:service_contexts_file:s0 "$STAGE/lower/system_etc_selinux/plat_service_contexts" 2>/dev/null
    return 0
}

# 1) 合并 system_ext / system framework：
#    正常情况下 KernelSU magic mount 已把模块文件挂到系统目录；
#    若内核 overlayfs 不支持 f2fs（如 5.10 MediaTek），KSU 挂载失败，则用 tmpfs 中转做兜底 overlay。
KSU_MOUNT_OK=0
if [ -f /system/framework/miui-compat-fix.jar ] && [ -f /system_ext/framework/com.xiaomi.nfc.jar ]; then
    KSU_MOUNT_OK=1
fi
log "KSU magic mount visible=$KSU_MOUNT_OK"
if [ "$KSU_MOUNT_OK" = "1" ]; then
    log "using KernelSU magic mount"
else
    log "KSU magic mount not visible, falling back to tmpfs overlay"
    if prepare_stage; then
        mount_overlay_tmpfs sys_ext_framework "$STAGE/lower/system_ext/framework" /system_ext/framework u:object_r:system_file:s0 SatelliteClient.jar
        mount_overlay_tmpfs sys_ext_etc_permissions "$STAGE/lower/system_ext/etc/permissions" /system_ext/etc/permissions u:object_r:system_file:s0 LineageParts.xml
        mount_overlay_tmpfs sys_ext_priv_app "$STAGE/lower/system_ext/priv-app" /system_ext/priv-app u:object_r:system_file:s0 AvatarPicker
        mount_overlay_tmpfs sys_ext_app "$STAGE/lower/system_ext/app" /system_ext/app u:object_r:system_file:s0 AccessibilityMenu
        mount_overlay_tmpfs system_framework "$STAGE/lower/system_framework" /system/framework u:object_r:system_file:s0 framework.jar
        if [ -d "$STAGE/lower/system_app_se" ]; then
            mount_overlay_tmpfs system_app_se "$STAGE/lower/system_app_se" /system/app/SecureElement u:object_r:system_file:s0 SecureElement.apk
        fi
        if [ -d "$STAGE/lower/system_etc_permissions" ]; then
            mount_overlay_tmpfs system_etc_permissions "$STAGE/lower/system_etc_permissions" /system/etc/permissions u:object_r:system_file:s0 NetworkStack.xml
        fi
        if [ -d "$STAGE/lower/system_etc_selinux" ]; then
            mount_overlay_tmpfs system_etc_selinux "$STAGE/lower/system_etc_selinux" /system/etc/selinux u:object_r:system_file:s0 plat_service_contexts
        fi
        if [ -d "$STAGE/lower/system_etc_sysconfig" ]; then
            probe_sys=$(ls /system/etc/sysconfig 2>/dev/null | head -n 1)
            mount_overlay_tmpfs system_etc_sysconfig "$STAGE/lower/system_etc_sysconfig" /system/etc/sysconfig u:object_r:system_file:s0 "$probe_sys"
        fi
        if [ -d "$STAGE/lower/system_etc_default_permissions" ]; then
            probe_dp=$(ls /system/etc/default-permissions 2>/dev/null | head -n 1)
            mount_overlay_tmpfs system_etc_default_permissions "$STAGE/lower/system_etc_default_permissions" /system/etc/default-permissions u:object_r:system_file:s0 "$probe_dp"
        fi
    else
        log "WARN prepare tmpfs stage failed"
    fi
fi

# 2) AOSP NFC 模式（Athens 路线）：
#    保留 NfcNciApex 与 com.android.nfc；不 bind APEX、不隐藏 NfcNci、不挂 NQNfcNci。
#    NfcCompat 作为 system_ext/priv-app 特权应用由 PMS 同 UID(android.uid.nfc) 扫描，
#    其 Application.onCreate 会 ServiceManager.addService("mi_nfc", ...)。
#    只需确认 plat_service_contexts 里 mi_nfc 标签就位（把 mi_nfc 归入 nfc_service）。
if grep -q '^mi_nfc ' /system/etc/selinux/plat_service_contexts 2>/dev/null; then
    log "mi_nfc service_context present"
else
    log "WARN mi_nfc service_context missing"
fi
if [ -e /apex/com.android.nfcservices ] || ls /system/apex/com.android.nfcservices.* >/dev/null 2>&1; then
    log "AOSP NFC APEX present (kept untouched)"
else
    log "WARN AOSP NFC APEX not found; AOSP com.android.nfc may be in /system"
fi

# 2b) KernelSU 模块 sepolicy.rule 兜底：live 注入 mi_nfc 服务注册规则
#     （servicemanager 启动早于 plat_service_contexts overlay，标签会落到 default_android_service）
if command -v ksud >/dev/null 2>&1; then
    if ksud sepolicy patch "allow nfc default_android_service service_manager add" >> "$LOG" 2>&1; then
        log "ksud sepolicy patch ok: nfc add default_android_service"
    else
        log "WARN ksud sepolicy patch failed (sepolicy.rule should still provide it)"
    fi
else
    log "WARN ksud not found in PATH; relying on sepolicy.rule"
fi

# 3) 关键文件存在性日志，便于首次真机排查
for f in /system_ext/priv-app/NfcCompat/NfcCompat.apk \
         /system/system_ext/priv-app/NfcCompat/NfcCompat.apk \
         /system_ext/framework/com.nxp.nfc.jar \
         /system_ext/framework/com.nxp.nfc.nq.jar \
         /system_ext/framework/com.xiaomi.nfc.jar \
         /system_ext/framework/micloud-sdk.jar \
         /system_ext/app/MIpay/lib/arm64/libmmkv.so \
         /system/framework/miui-compat-fix.jar \
         /system/app/SecureElement/SecureElement.apk \
         /system/framework/org.apache.http.legacy.jar \
         /system/framework/com.android.nfc_extras.jar \
         /system/framework/com.tms.nfc.jar; do
    if [ -f "$f" ]; then
        log "present: $f"
    else
        log "WARN missing: $f"
    fi
done

log "post-fs-data done (v0.8.1, AOSP NFC + NfcCompat mi_nfc + SE fullaccess)"
exit 0
