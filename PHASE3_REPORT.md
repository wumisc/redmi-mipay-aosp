# Phase 3 执行报告 · AOSP/PixelOS 17 结构对照与模块 v0.2

> **2026-12-16 修正**：v0.2 模块把 `/system` 分区文件误放到 `module/system/system/...`（Magisk 下会映射到不存在的 `/system/system/...`）；v0.3 已修正为 `module/system/framework`、`module/system/etc/permissions`、`module/system/priv-app/NfcNci/.replace`，`/system_ext` 仍用 `module/system/system_ext/...`。以本目录当前 `module/` 与 `PHASE4_LOS_REPORT.md` 为准。

日期：2026-12-16
目标机：REDMI K90 至尊版（warsaw，M332BF），HyperOS 4.0.11.0.XHPCNXM（Android 17）
交付物：`dist/redmi-mipay-aosp-poc-v0.2-poc.zip`（121 MB）

## 1. 迅雷云盘找包结果

- 按你的提示登录了迅雷云盘网页（pan.xunlei.com）。网页版顶部搜索框只搜“我的文件”（0 条结果），
  没有 App 里的公开资源/共享搜索入口；搜“安卓刷机包”在网页云盘里搜不到公开分享。
- ROM 乐园确实有 **warsaw PixelOS17**（作者 JK无梦，2026-12-08，Android 17）：
  `http://www.romleyuan.com/rom/info?romid=7bae3e50-a046-4bcf-837c-250eb4f3e8c6`
  但页面 JS 检测到付费 ROM，跳转到 `/lec/read?id=1445`（0.1 元赞助后加 QQ 群取包），没有公开直链，未绕过付费页。
- 结论：**还需要你在手机迅雷 App 里搜“安卓刷机包 / warsaw / PixelOS17”，把找到的公开分享链接发我**
  （`https://pan.xunlei.com/s/...` 形式），或用别的渠道把刷机包下载好发来（或告诉我可用的公开直链）。
  在拿到整包之前，本阶段先用公开源码与设备树完成了 AOSP 17 对照和模块改造。

## 2. PixelOS 17 的 NFC 栈对照（公开源码）

参考：`PixelOS-AOSP/android_packages_modules_Nfc`（分支 `seventeen`）、
`PixelOS-AOSP/android_build_release`（分支 `seventeen`）、
`lrqtech/android_device_xiaomi_warsaw_lineage24`（分支 `lineage-24.0`，warsaw AOSP 17 设备树）。

### 2.1 AOSP/PixelOS 17 的 NFC 应用

| 项目 | PixelOS 17 默认（NfcNci） | AOSP 可选（Nfc 模块 APEX） |
|---|---|---|
| 包名 | `com.android.nfc` | `com.android.nfc` |
| 模块/产物 | `NfcNci`（`packages/modules/Nfc/NfcNci`） | `com.android.nfcservices`（`packages/modules/Nfc/apex`） |
| sharedUserId | `android.uid.nfc` | `android.uid.nfc` |
| 签名 | `certificate: "platform"`（platform 密钥） | `certificate: "nfc"`（nfc 密钥） |
| 特权应用 | 是（`privileged: true`） | 是（随 APEX 下发） |
| 默认选择 | PixelOS `flag_values.textproto` 中 `RELEASE_PACKAGE_NFC_STACK = NfcNci` | 需要把 release flag 改成 `com.android.nfcservices` 才会走 APEX |

与国行 `NQNfcNci.apk` 的冲突点：
- 包名同为 `com.android.nfc`；
- 都声明 `sharedUserId="android.uid.nfc"`；
- 但 PixelOS 的 `NfcNci` 用 **platform 证书**，国行 `NQNfcNci` 用 **MIUI 证书**
  （sha256 `C9009D01...2149025`）。同一个 shared UID 下两者不能共存；
  在 PixelOS 上必须先把 AOSP 自带 `NfcNci` 隐藏/删除，再让 MIUI 版成为 `android.uid.nfc` 的唯一初始声明者。
- MIUI 版还要求 manifest 里的必需共享库：`com.nxp.nfc.nq`、`com.xiaomi.nfc`；
  `MITSMClient` 额外用 `com.android.nfc_extras`、`com.tms.nfc`、`com.st.android.nfc_extensions_16`。

### 2.2 HAL / eSE / 配置文件路径

- PixelOS 17 的 AOSP `libnfc-nci` 通过 AIDL 绑定 **`android.hardware.nfc.INfc/default`**，
  配置搜索顺序：`/product/etc/` → `/odm/etc/` → `/vendor/etc/` → `/system_ext/etc/` → `/etc/`
  → `/apex/com.android.nfcservices/etc/`，文件名 `libnfc-nci.conf`、`libnfc-nxp.conf`
  （另有 `/data/vendor/nfc/*-update.conf` 覆盖层）。
- warsaw 的 LineageOS 24 设备树（保留 stock vendor）里，VINTF manifest 明确声明了：
  - `android.hardware.nfc.INfc/default`（NXP AIDL NFC HAL，`android.hardware.nqnfc-service.nxp`）
  - `android.hardware.secure_element.ISecureElement/eSE1`（AOSP secure_element 服务）
  - `vendor.nxp.nxpnfc_aidl.INxpNfc/default`（NXP 私有 AIDL 扩展）
- 设备树也确认 vendor 里保留 NXP 固件/库：`android.hardware.nqnfc-service.nxp`、`libnqnfc-nci.so`、
  `libsn100u_fw.so` / `libsn220u_fw.so`、`libsn300u_fw.so`、`libnq-nci.so` 等，
  以及 `/odm/etc/libnfc-nci.conf`、`/odm/etc/libnfc-nxp.conf`。

### 2.3 对模块的影响

1. 把国行 `NQNfcNci.apk` 从 `/product/pangu/system/app/` 挪到 `/system_ext/priv-app/NQNfcNci/`；
2. 用 `.replace` 隐藏 PixelOS 自带 `NfcNci`（`/system/priv-app/NfcNci`、`/system/app/NfcNci`、
   `/system_ext/priv-app/NfcNci`、`/system_ext/app/NfcNci` 四个可能位置都放占位）；
3. 如果实测 `pm path com.android.nfc` 指向 `/apex/...`，说明该 PixelOS 构建改了 release flag 走 APEX，
   `.replace` 方案不适用，需要改成停用/替换 `com.android.nfcservices` APEX（见 §4 待验证项）。

## 3. 模块 v0.2-poc 的改动

新脚本：`tools/stage-module-v2.py`（从 `staging/module/system` 重排生成 `module/system`）；
校验脚本：`tools/verify-module.py`；打包产物：`dist/redmi-mipay-aosp-poc-v0.2-poc.zip`。

| 原 stock 路径 | v0.2 模块路径 | 原因 |
|---|---|---|
| `product/pangu/system/app/NQNfcNci` | `system/system_ext/priv-app/NQNfcNci` | AOSP 扫描 system_ext/priv-app；privileged 应用 |
| `product/app/MITSMClient` | `system/system_ext/priv-app/MITSMClient` | 需特权权限，配合 privapp allowlist |
| `product/app/MINextpay` | `system/system_ext/app/MINextpay` | 普通系统应用 |
| `product/app/UPTsmService` | `system/system_ext/app/UPTsmService` | 普通系统应用（APK 内已带全部 so） |
| `product/data-app/MIpay` | `system/system_ext/app/MIpay` | `data-app` 不是 AOSP 扫描路径 |
| `system_ext/framework/*.jar` | `system/system_ext/framework/*.jar` | 同名保留；权限 XML 路径改为 `/system_ext/framework/...` |
| `product/pangu/.../system/framework/com.tms.nfc.jar` 等 | `system/system/framework/com.tms.nfc.jar`、`com.tms.cosdl.jar`、`com.android.nfc_extras.jar` | 权限 XML 指向 `/system/framework/` |
| `system_ext/etc/permissions/*.xml`、`pangu/.../permissions/*.xml` | `system/system_ext/etc/permissions/*.xml` | AOSP 会扫描 system_ext/etc/permissions |

新增/修改：
- `privapp-permissions-nqnfcnci.xml`：`com.android.nfc` 全部 76 个请求权限的 allowlist；
- `privapp-permissions-mitsmclient.xml`：`com.miui.tsmclient` 全部 54 个请求权限的 allowlist；
- `miui-nfc-compat.xml`：声明 `com.miui.permission.ACCESS_ESE` 为 `normal`（PixelOS 没有 MIUI 平台权限定义）；
  `com.miui.nfc.permission.HCI_EVENT` / `SEND_HCI_EVENT` 已由 NQNfcNci manifest 自己声明，无需补；
- `module.prop` 升到 `v0.2-poc`；`customize.sh` 检查核心文件、检测 `com.android.nfcservices.apex` 并提示；
- `post-fs-data.sh`：用 `resetprop`（有则用）补齐 `ro.vendor.se.type`、`ro.se.type`、
  `ro.miui.region`、`ro.miui.cust_variant`；已设置或 resetprop 不可用则跳过；
- `tools/collect-device-info.sh` 增加“类原生 AOSP 17 NFC 栈检查”段（apex、`pm path`、HAL service、bootclasspath）。

## 4. 自检结果与待验证项

已通过：
- `python3 tools/verify-module.py` 输出 `[OK]`（核心文件齐全、无残留 product/pangu 路径、
  权限 XML 全指向 `/system_ext/framework/` 或 `/system/framework/`、所有 XML 可解析、5 个 APK 为完整 zip）；
- `bash tools/build-module.sh` 生成 `dist/redmi-mipay-aosp-poc-v0.2-poc.zip`（121 MB，59 个条目）。

待真机/整包验证（Phase 4）：
1. **PixelOS 的 `NfcNci` 实际位置**：`pm path com.android.nfc` 是 `/system/priv-app/NfcNci/...`、
   `/system_ext/...` 还是 `/apex/com.android.nfcservices@.../...`；
2. **bootclasspath 缺口**：PixelOS 默认 bootclasspath 不含 `miui-framework.jar` / `miuix.jar`，
   NQNfcNci 用到 `miui.os.Build`、`miuix.*` 时可能 `NoClassDefFoundError`；
   备选方案：给 APK 增加 `<uses-library>` 后重签，或做 LSPosed 小补丁；
3. **vendor HAL 是否真在**：`service list | grep -iE "nfc|secure_element|ese|nxp"` 应有
   `android.hardware.nfc.INfc/default`、`android.hardware.secure_element.ISecureElement/eSE1`、
   `vendor.nxp.nxpnfc_aidl.INxpNfc/default`；
4. **权限/SELinux**：`logcat` 重点看 `avc: denied`（`nfc` 域、`hal_nfc_*`、`secure_element`）；
5. **小米 TSM 风控**：登录/开卡是否接受非 HyperOS fingerprint/系统属性。

Phase 4 建议命令（刷入模块并重启后）：
```sh
adb shell su -c 'sh /data/local/tmp/collect-device-info.sh' > pixelos-device-info.txt
adb shell 'logcat -b all -d | grep -iE "NfcService|NQNfcNci|tsmclient|secure_element|eSE|avc: denied"' > nfc-logcat.txt
adb shell pm path com.android.nfc
adb shell dumpsys package com.android.nfc | grep -E "sharedUser|signatures|codePath|versionName"
```

## 5. 仍需你提供

1. 迅雷 App 里搜“安卓刷机包”找到的 **warsaw PixelOS17 分享链接**（或下载好的刷机包/可访问直链）；
2. 刷入 PixelOS 后跑一次 `collect-device-info.sh`（或至少给出 `pm path com.android.nfc` 与 `service list | grep -i nfc` 的输出）。
