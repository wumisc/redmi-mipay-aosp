#!/system/bin/sh
# ==========================================================
# Redmi MiPay on AOSP v1.1.1 · post-fs-data
# - resetprop 伪装 eSE / CN 区域 / HyperOS 身份属性
# - 清理旧版运行时残留与包缓存
# - 统一模块文件 SELinux 标签，交给 KernelSU magic mount 挂载
# - 保留 AOSP NFC + NfcNciApex；由 NfcCompat 在 nfc UID 注册 mi_nfc
# - 不再自建 tmpfs overlay：KernelSU 自己会覆盖 /system、/system_ext；
#   两套 overlay 嵌套会让早期启动 framework-res.apk 间歇性读取失败，
#   导致全系统 Resources 为 null、SystemUI 崩溃循环。
# 所有失败都只记录日志，不阻断开机
# ==========================================================

MODDIR=${0%/*}
LOG=/data/adb/redmi-mipay-aosp-v04.log

log() {
    echo "$(date '+%F %T') $*" >> "$LOG" 2>/dev/null
}

log "post-fs-data begin (v1.1.1, KernelSU magic mount only, no tmpfs overlay)"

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

# 清理 v1.1.0 及更早版本可能留下的 tmpfs 中转目录
# （旧版 post-fs-data 会把整个 system_ext 拷贝到 /data/local/tmp/.mipay-ovl 并做叠加挂载）
rm -rf /data/local/tmp/.mipay-ovl 2>/dev/null

# 清理 v0.4.x 遗留的 Global 账号/云服务目录（防止同时挂出同包名两份 APK）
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

# 统一 SELinux label，避免 KernelSU / Hybrid Mount 挂载后被 nfc / priv_app 拒绝读取
chcon -R u:object_r:system_file:s0 "$MODDIR/system" 2>/dev/null
[ -f "$MODDIR/system/etc/selinux/plat_service_contexts" ] && \
    chcon u:object_r:service_contexts_file:s0 "$MODDIR/system/etc/selinux/plat_service_contexts" 2>/dev/null

# 1) AOSP NFC 模式（Athens 路线）：
#    保留 NfcNciApex 与 com.android.nfc；不 bind APEX、不隐藏 NfcNci、不挂 NQNfcNci。
#    NfcCompat 作为 system_ext/priv-app 特权应用由 PMS 同 UID(android.uid.nfc) 扫描，
#    其 Application.onCreate 会 ServiceManager.addService("mi_nfc", ...)。
#    post-fs-data 阶段 KernelSU magic mount 尚未挂载，这里只检查模块源文件中的标签。
if grep -q '^mi_nfc ' "$MODDIR/system/etc/selinux/plat_service_contexts" 2>/dev/null; then
    log "mi_nfc service_context staged ok"
else
    log "WARN mi_nfc service_context missing in module overlay"
fi
if [ -e /apex/com.android.nfcservices ] || ls /system/apex/com.android.nfcservices.* >/dev/null 2>&1; then
    log "AOSP NFC APEX present (kept untouched)"
else
    log "WARN AOSP NFC APEX not found; AOSP com.android.nfc may be in /system"
fi

# 2) KernelSU 模块 sepolicy.rule 兜底：live 注入 mi_nfc 服务注册规则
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

# 3) 校验模块源文件完整（实际 /system 覆盖是否生效由 service.sh 在启动完成后校验）
staged_ok=0
staged_missing=0
for rel in \
    system/system_ext/priv-app/NfcCompat/NfcCompat.apk \
    system/system_ext/framework/com.nxp.nfc.jar \
    system/system_ext/framework/com.nxp.nfc.nq.jar \
    system/system_ext/framework/com.xiaomi.nfc.jar \
    system/system_ext/framework/micloud-sdk.jar \
    system/system_ext/framework/miui-framework.jar \
    system/system_ext/app/MIpay/lib/arm64/libmmkv.so \
    system/framework/miui-compat-fix.jar \
    system/framework/org.apache.http.legacy.jar \
    system/framework/com.android.nfc_extras.jar \
    system/framework/com.tms.nfc.jar \
    system/framework/com.tms.cosdl.jar \
    system/app/SecureElement/SecureElement.apk; do
    if [ -f "$MODDIR/$rel" ]; then
        staged_ok=$((staged_ok + 1))
    else
        staged_missing=$((staged_missing + 1))
        log "WARN staged missing: $rel"
    fi
done
log "module staged files: ok=$staged_ok missing=$staged_missing"

log "post-fs-data done (v1.1.1, staged_only; KernelSU magic mount pending)"
exit 0
