# Redmi MiPay on AOSP · v0.8.1「Athens 致敬版」

面向 **xaga / Redmi Note 11T Pro+（22041216C）**、Project Infinity-X 4.3（Android 17 / LineageOS 24 基线）、KernelSU。
基于国行 HyperOS 4 资产：小米账号、小米云服务、小米云盘、小米相册、小米钱包、小米智能卡（交通卡/门禁卡）。
v0.8.1 已在真机验证（见仓库根目录 `README.md`）。

## v0.8.1 要点

- **AOSP NFC 保留 + NfcCompat(`io.github.wumisc.minfc`)**：`sharedUserId="android.uid.nfc"`、nfc 证书签名，启动时注册 `mi_nfc` Binder（`IMiNfcAdapter` 事务号对齐），配合 `sepolicy.rule` 持久放行；`com.nxp.nfc.nq` 指向现代 NXP 实现别名。
- **CN MITSMClient 补丁**：knownCerts + `TSMFeatureProvider` 放行原签钱包 + versionCode 4366（nfc 证书重签）。
- **SecureElement OMAPI 补丁**：`system/app/SecureElement/SecureElement.apk` 替换 `AccessControlEnforcer.readSecurityProfile()` 为 `mUseArf=false; mUseAra=false; mFullAccess=true`，用 AOSP platform testkey 重签（与 `android.uid.se` 共享 UID 签名一致），解决重签 CN TSM 被 eSE ARA-M 拒绝导致的“NFC 异常”。
- **钱包 `IdProviderImpl` 修复**：`system/framework/org.apache.http.legacy.jar` 追加 `classes2.dex` 兼容桩（`IdProviderImpl` 等），无需重签钱包。
- **开机授权修复**：`service.sh` 中 `pm install/pm grant` 等输出重定向到 `/dev/null`（不再写 `/data/adb` 日志，避免 `Failure calling service package`）；补 `GET_ACCOUNTS` 等权限；`boot_completed` 后 `sleep 45` 再等待 package service 连续 3 次就绪；每次授权后打印 `grants done: <pkg>`。
- **CN 全栈**：账号、云服务、云盘、相册、钱包（原签）、MINextpay、UPTsmService（银联原签）、LSPosed 兼容模块 `io.github.wumisc.xiaomiport`。

## 模块内布局（二进制仅存在于构建产物，不入 Git）

```
files/XiaomiPortLsposed.apk                          LSPosed 兼容模块 APK（首次开机自动安装）
files/MuyuMiCloudPerms.apk                           权限声明 APK
system/framework/miui-compat-fix.jar                 兼容桩 dex
system/framework/org.apache.http.legacy.jar          原 AOSP jar + 兼容桩 classes2.dex
system/framework/com.android.nfc_extras.jar / com.tms.nfc.jar / com.tms.cosdl.jar
system/app/SecureElement/SecureElement.apk            OMAPI fullaccess 补丁版（platform key 签名）
system/etc/permissions/com.android.nfc_extras.xml
system/etc/selinux/plat_service_contexts             mi_nfc → nfc_service
system/etc/sysconfig/config-xiaomi-cn-sync.xml       hidden API 白名单 / 省电白名单 / 相册同步配置
system/system_ext/priv-app/NfcCompat/NfcCompat.apk   mi_nfc 注册器
system/system_ext/priv-app/MITSMClient/MITSMClient.apk  CN TSM 补丁版
system/system_ext/priv-app/MIUIXiaomiAccount / MIUICloudService / MiuiGallery
system/system_ext/app/MiDrive / MINextpay / MIpay / UPTsmService / MiuiSecurityCenterProxy
system/system_ext/framework/...                      NXP 别名、com.xiaomi.nfc.jar、miui-framework.jar、miuix.jar、micloud-sdk.jar
post-fs-data.sh / service.sh / customize.sh / module.prop / system.prop / sepolicy.rule
```

## 刷入 / 升级（KernelSU）

1. KernelSU 管理器刷入模块 zip → 重启。
2. 首次开机等待 `service.sh` 自动安装 LSPosed 兼容模块并授权（约 1 分钟）。
3. 打开 LSPosed 管理器 → 启用「小米服务栈兼容模块」→ 勾选 7 个作用域：
   `com.xiaomi.account`、`com.miui.cloudservice`、`com.miui.tsmclient`、`com.mipay.wallet`、`com.miui.nextpay`、`com.miui.gallery`、`com.miui.newmidrive`。
   **不要勾选 `com.android.nfc`**。
4. 重启后查看 `/data/adb/redmi-mipay-aosp-v04.log`：确认 `tmpfs overlay ok: /system/app/SecureElement`、`grants done:` 全部出现、`mi_nfc binder registered=1`。
5. 确认小米账号已登录，再打开小米钱包 / 智能卡 / 云服务 / 云盘 / 相册。