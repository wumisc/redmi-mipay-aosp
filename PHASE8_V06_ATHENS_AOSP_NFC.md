# Phase 8 · v0.6「Athens 致敬版」：AOSP NFC + NfcCompat(mi_nfc) + CN TSM 补丁

> 目标设备：xaga / Redmi Note 11T Pro+（22041216C），Project Infinity-X 4.3（Android 17 / LineageOS 24 基线），KernelSU + LSPosed。
> 参考作业：Athens（YuanHuakk/athens_manifest，`077a031`，Apache-2.0，https://github.com/YuanHuakk/athens_manifest ）。
> 状态：**静态构建 + 自检全部通过；尚未真机验证**（设备已下机）。

## 1. 为什么换 Athens 路线

v0.5 走的是「用小米 NQNfcNci 替换 AOSP NFC APEX」的 stock 路线，在真机上卡在 native 层：

- `NfcAdaptation::InitializeHalDeviceContext: INfc::getService()` 一直卡死；
- 继续补 SELinux / APEX bind 风险高，还会破坏 AOSP NFC 原生功能。

Athens 的作业给出了另一条更干净的路（非 stock NFC 路线）：

1. **保留 AOSP `com.android.nfc` 与 `NfcNciApex`**，不替换 APEX、不隐藏/不覆盖 AOSP NFC；
2. 新增一个与 `com.android.nfc` 同 UID（`android.uid.nfc`）、同 nfc 证书签名的特权应用 **NfcCompat**，在 `Application.onCreate` 中向 `ServiceManager` 注册 **`mi_nfc`** 服务；
3. 把 `com.nxp.nfc.nq` 这个库名映射到**现代 NXP 实现**（走 AOSP `NfcOemExtension` / `sendVendorNciMessage`），而不是 AOSP 已删除的旧 vendor interface；
4. 对国行 `MITSMClient` 额外打两处补丁：三个 signature 权限加小米 `knownCerts`，`TSMFeatureProvider` 放行原签 `com.mipay.wallet`；
5. 钱包 CTA 同意流程返回 `RESULT_FIRST_USER (1)`（Athens 的 `TsmConsentActivity` 语义），而不是错误的 `RESULT_OK (-1)`。

## 2. v0.6 实际改动清单

### 2.1 NFC 栈（核心）

| 项 | v0.5 | v0.6（Athens 路线） |
|---|---|---|
| AOSP NFC APEX / `com.android.nfc` | bind 替换 APEX、`.replace` 隐藏 AOSP NfcNci | **原样保留** |
| 小米 NFC 服务 | NQNfcNci + native `nfc_libs` | **删除**；由 `NfcCompat` 注册 `mi_nfc` |
| `com.nxp.nfc.nq` 库 | 旧 `com.nxp.nfc.nq.jar`（旧 vendor interface） | `com.nxp.nfc.nq.xml` + `com.nxp.nfc.nq.jar`（与 `com.nxp.nfc.jar` 同字节的现代实现） |
| `plat_service_contexts` | 无 `mi_nfc` | 追加 `mi_nfc u:object_r:nfc_service:s0`，且位于通配 `*` 之前 |
| LSPosed 注入 `com.android.nfc` | 需要（旧栈探针） | **不需要**，已从 8 个作用域减为 7 个 |

**NfcCompat（`compat/nfc-compat/`）**

- 包名 `io.github.wumisc.minfc`，`sharedUserId="android.uid.nfc"`，nfc 证书签名，`persistent`、`directBootAware`、`defaultToDeviceProtectedStorage`，minSdk 28 / targetSdk 36，versionCode 1 / versionName 1.0.0。
- Manifest 声明 `<uses-library android:name="com.nxp.nfc.nq" android:required="false" />` 与 `NFC` / `WRITE_SECURE_SETTINGS` 权限；`privapp-permissions-io.github.wumisc.minfc.xml` 放行 `WRITE_SECURE_SETTINGS`。
- `IMiNfcAdapter.aidl` 保留国行 29 方法接口的 7 个关键方法并严格对齐事务号：

  | 方法 | 事务号（= AIDL 声明 id + 1） |
  |---|---|
  | `getSeRouting()` | 1 |
  | `getVersion()` | 10 |
  | `getFeatureVersion(String)` | 11 |
  | `activateSeInterface()` | 22 |
  | `deactivateSeInterface()` | 23 |
  | `stopPoll(int)` | 24 |
  | `startPoll()` | 25 |

  已反编译国行 `com.xiaomi.nfc.jar` 的 `IMiNfcAdapter$Stub` 逐一核对（1/10/11/22/23/24/25 完全一致）。
- 逻辑照 Athens 实现：
  - `register mi_nfc` 包 try/catch，失败只写 logcat，不 crash loop；
  - `enforceAccess()` 要求调用 UID 为 NFC UID（TSM 同 UID）且有 `WRITE_SECURE_SETTINGS`；
  - `getFeatureVersion("NXP_MW") = 16`，让 TSM 走 `MiNfcAdapter` 无参 `startPoll()` / `stopPoll(1)` 路径；
  - `stopPoll(1)` 通过 `NfcAdapter.getNfcOemExtension().pausePolling(timeout)` 暂停轮询（最多 30 秒，且由 `NfcService` 自身兜底超时恢复）；
  - `startPoll()` 提前恢复并清理 eSE 状态；`activate/deactivateSeInterface()` 通过反射现代 `com.nxp.nfc.NxpNfcAdapter` 的 2 参数工厂 + 方法调用；
  - eSE 关闭失败时保留 `CLEANUP_REQUIRED` 并重试，避免门禁轮询租约泄漏。

**TSM 反射调用核对**：国行 MITSMClient 26.12 的 `x6/n`（`NfcNxpExtensionsV2`）通过反射实例化 `com.xiaomi.nfc.MiNfcAdapter(Context)`，再调用无参 `startPoll()` 与 `stopPoll(int=1)`；与 NfcCompat 的 7 方法 AIDL 及 `getFeatureVersion("NXP_MW")=16` 路径匹配。另保留 `x6/m`（旧 NXP 路径）兼容。

### 2.2 CN MITSMClient（`tools/patch-tsm-athens.py`）

- 使用 `tools/smali/`（smali/baksmali 3.0.10）解包国行 `MITSMClient-26.12.15.403.f.apk`：
  - Manifest 三个 signature 权限（`CALL_PUBLIC_TSM_FEATURE_SERVICE` / `CTA_CONFIRM` / `TSM_GROUP`）增加 `android:knownCerts="C9009D01...2149025"`（小米原签 SHA-256）并把 `protectionLevel` 改为 `0x08000012`（`signature|privileged|knownSigner`）；
  - `TSMFeatureProvider.call()` 补 `athensIsWalletFeatureCaller`：`checkSignatures==0` 或等于原签 `com.mipay.wallet` 时放行；
  - versionCode 4365 → 4366，促使升级时 PMS 重新解析权限定义（`aapt2 dump xmltree` 因 Raw 重复显示 SHA 两次，共 6 次，属正常）；
  - 替换 `classes.dex` 后保留 `classes2/3.dex`，去掉旧 `META-INF` 签名，对齐并用 Lineage `nfc` 证书重签。
- 钱包保持小米原签，不重签；因此依赖 `knownCerts` + `TSMFeatureProvider` 补丁获得权限与 feature 查询。
- `DeviceInfoImpl` / `CardInfo` / `o4` / `t5.d` 的 LSPosed hook 保留；国行 `DeviceInfoImpl` 自带 VAID fallback。

### 2.3 CTA 代理（`compat/cta-proxy/`）

- `CtaDeclareActivity` 返回结果从 `RESULT_OK (-1)` 改为 `RESULT_FIRST_USER (1)`（APK versionCode 2 / versionName 1.1）。
- Manifest 增加 `SYSTEM_PERMISSION_DECLARE` 动作。
- 依据：TSM `j8/g.Y2()` 对 `CTA_DECLARE` 结果 `-3` 走内部确认、`1` 接受、其他走拒绝；`CTAHelper.checkCTA` 自身已 catch `ActivityNotFoundException` 并回调 `onCTAConfirmed`，无需额外 patch。

### 2.4 LSPosed 兼容模块 0.6（`io.github.wumisc.xiaomiport`）

- `versionCode 6 / versionName 0.6`；作用域改为 7 个：
  `com.xiaomi.account`、`com.miui.cloudservice`、`com.miui.tsmclient`、`com.mipay.wallet`、`com.miui.nextpay`、`com.miui.gallery`、`com.miui.newmidrive`。
- **不再注入 `com.android.nfc`**：保持 AOSP NFC 原样，避免父 ClassLoader 注入干扰 AOSP NFC。
- 父 ClassLoader 支持库从旧 `com.nxp.nfc.nq.jar` 改成现代 `com.nxp.nfc.jar`；`miui-compat-fix.jar` 仍前插到目标 dexElements，解决 APK 自带 `MiuiIntent` 覆盖。
- `XposedInit.getDeviceModel()` 通过反射读取 `ro.product.mod_device`（默认 `xaga`），替代硬编码 warsaw；`DeviceInfoImpl.getDeviceModel` 返回该值。
- `SettingsActivity` 与 `strings.xml` 更新为 v0.6 / 7 作用域说明。

### 2.5 系统属性与隐藏 API

- `module/system.prop` 与 `post-fs-data.sh`：`ro.product.mod_device=xaga`（xaga 国行），保留 HyperOS 4.0.11 身份与 CN 区域属性。
- `config-xiaomi-cn-sync.xml` 的 `hidden-api-whitelisted-app` 增加：`com.miui.tsmclient`、`com.mipay.wallet`、`com.miui.nextpay`、`io.github.wumisc.minfc`（连同账号/云服务/相册/云盘）。
- 保留 `allow-in-power-save`（云服务/相册/云盘）。

### 2.6 脚本与升级清理

- `module/post-fs-data.sh` 重写：
  - 去掉 APEX bind / NQNfcNci / `.replace` / 隐藏 AOSP 逻辑；
  - 清理旧版模块目录内残留 `NQNfcNci`、`nfc_libs`、`system_ext/lib64` 及旧 `NfcNci` 目录；
  - 清理 `/data/system/package_cache/*/{NQNfcNci*,NfcNciApex*,com.android.nfcservices*}`；
  - 保留 tmpfs overlay 兜底（针对 f2fs overlayfs 不兼容内核）与 SELinux label 修正；
  - 日志检查 `mi_nfc` service_context、AOSP NFC APEX 存在性、NfcCompat / 两个 NXP jar / `com.xiaomi.nfc.jar` 等关键文件。
- `module/service.sh`：版本检查 0.6；等待并检测 `service list` 中的 `mi_nfc`（最多 15 秒）；失败时抓取 `WumiscMiNfcCompat|NfcService|AndroidRuntime` logcat；记录 `pm path io.github.wumisc.minfc` 等路径。
- `module/customize.sh`：必需文件清单更新（NfcCompat、`com.nxp.nfc.nq.jar` 等）；提示 7 个 LSPosed 作用域且不要勾选 `com.android.nfc`。

## 3. 静态自检结果（`python3 tools/verify-module.py`）

全部 `[OK]`，覆盖：

- 旧 NFC 栈残留检查：无 `NQNfcNci`、无 `privapp-permissions-nqnfcnci.xml`、无 `nfc_libs`、无 `system_ext/lib64`、无 `NfcNci` 目录、无 `NfcNciApex`；
- `NfcCompat.apk`：`package=io.github.wumisc.minfc`、`sharedUserId=android.uid.nfc`、`persistent=true`、`directBootAware=true`、`defaultToDeviceProtectedStorage=true`、`uses-library com.nxp.nfc.nq`；dex 含 `mi_nfc` / `IMiNfcAdapter` / `NfcOemExtension` / `NxpNfcAdapter` / `getNxpNfcAdapter`；签名 nfc 证书；
- `MITSMClient.apk`：3 个 `knownCerts`、小米 SHA-256、3 个 `0x08000012`、dex 含 `athensIsWalletFeatureCaller` + `com.mipay.wallet`、versionCode 4366；签名 nfc 证书；
- `com.nxp.nfc.nq.xml` → `/system_ext/framework/com.nxp.nfc.nq.jar`；`com.nxp.nfc.nq.jar` 与 `com.nxp.nfc.jar` 字节一致；`com.xiaomi.nfc.jar` 为 3 dex 且含 `IWindowSecureChangeListener` 桩；
- `plat_service_contexts` 含 `mi_nfc` 且在 `*` 之前；
- LSPosed 0.6 Manifest（xposedmodule、versionName 0.6）与 dex（注入 `com.nxp.nfc.jar`，无旧 `com.nxp.nfc.nq.jar`），`miui-compat-fix.jar` 与模块 APK 同字节；
- CN 账号/云服务/相册/云盘/智能卡/钱包/Nextpay 签名指纹、privapp allowlist、`config-xiaomi-cn-sync.xml` 配置项；
- `module.prop` v0.6 / versionCode 11。

## 4. 刷入步骤（真机）

1. 备份当前系统与 LSPosed 配置；确认 KernelSU 正常工作。
2. KernelSU 管理器卸载旧版 `redmi-mipay-aosp-poc`（若已装 v0.5），重启一次。
3. 刷入 `redmi-mipay-aosp-poc-v0.6.0-athens-aosp-nfc-los24.zip`，重启；等待首次开机 `service.sh` 完成（约 1–2 分钟）。
4. 打开 **LSPosed 管理器** → 启用「小米服务栈兼容模块」`io.github.wumisc.xiaomiport` → 勾选 7 个作用域（账号/云服务/智能卡/钱包/Nextpay/相册/云盘），**不要勾选 `com.android.nfc`**。
5. 再重启一次。
6. 查看 `/data/adb/redmi-mipay-aosp-v04.log`：
   - 应看到 `mi_nfc service_context present`、`mi_nfc binder registered=1`、`pm path io.github.wumisc.minfc -> /system_ext/priv-app/NfcCompat/NfcCompat.apk`；
   - 若 `mi_nfc binder registered=0`，看 `logcat` 中 `WumiscMiNfcCompat`、`AndroidRuntime`、`avc.*nfc`。
7. 先登录小米账号 → 确认云服务/相册/云盘同步 → 再打开钱包/智能卡，用新卡/小额卡测试开卡与门禁。

### 排查命令

```sh
adb shell su -c 'cat /data/adb/redmi-mipay-aosp-v04.log'
adb shell su -c 'service list | grep -E "mi_nfc|^nfc"'
adb shell su -c 'dumpsys package com.miui.tsmclient | grep -E "versionName|sharedUser"'
adb shell su -c 'pm path io.github.wumisc.minfc; pm path com.android.nfc'
adb shell su -c 'dmesg | grep -iE "avc.*(nfc|mi_nfc)" | tail -n 40'
adb logcat -d | grep -iE 'WumiscMiNfcCompat|XiaomiPort|NfcService|AndroidRuntime'
```

## 5. 仍待真机验证的风险点

1. `NfcCompat` 的 hidden API 访问是否被 `config-xiaomi-cn-sync.xml` 正确豁免（`NfcOemExtension` / `ServiceManager` / `NxpNfcAdapter` 反射）。
2. SELinux 是否允许 `nfc` 域对 `nfc_service` 执行 `add`（`mi_nfc` 标签是否在 servicemanager 启动前可见；若 `mi_nfc` 注册被拒，日志会显示 `mi_nfc binder registered=0`）。
3. `plat_service_contexts` 在 KernelSU magic mount / tmpfs overlay 下是否及时生效。
4. 现代 `NxpNfcAdapter` 的 2 参数工厂与 `activateSeInterface/deactivateSeInterface` 反射调用在 xaga 的 eSE 上是否成功。
5. `NfcCompat` 与 `com.android.nfc` 共享 UID/签名后 PMS 是否认可（若签名不一致将无法注册）。
6. TSM versionCode 4366 是否触发小米服务端校验异常。
7. `ro.product.mod_device=xaga` 与 Project Infinity-X 实际机型指纹的一致性；如换其他机型（如 warsaw），需同步改 `system.prop` / `post-fs-data.sh` 默认值。
8. `com.xiaomi.nfc.jar` 与 NfcCompat 内各自一份 `IMiNfcAdapter` 类处于不同 ClassLoader，目前只靠事务号与 Parcel 布局一致保证互通；真机需验证 `startPoll/stopPoll` 实际调用成功。

## 6. 相关文件与产物

- 模块完整包：`dist/redmi-mipay-aosp-poc-v0.6.0-athens-aosp-nfc-los24.zip`（250 MB，87 文件，SHA-256 `59c629861eb2208359a0d6ca6d5c6d1f52c3e633d53f4c7e4dc88b61207d5341`）
- 构建脚本：`tools/prepare-los-v06.py`、`tools/patch-tsm-athens.py`
- NfcCompat 源码：`compat/nfc-compat/`
- 自检脚本：`tools/verify-module.py`
- 第三方许可：`THIRD_PARTY_NOTICES.md`、`LICENSES/Apache-2.0.txt`
- 历史 v0.5 文档：`PHASE7_V05_CN_FULLSTACK.md`
