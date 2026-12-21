# Phase 4（前置）· LineageOS 24（lOS）专项检查与 v0.3 模块

> 日期：2026-12-16
> 目标：按用户要求先拿 **warsaw LineageOS 24** 测试小米智能卡移植。本轮完成源码/构建核查与 v0.3 静态兼容改造；**真机测试因缺少可刷 LOS 整包暂时阻塞**。

## 1. 用户给的仓库核查

- 仓库：`https://github.com/942314336/warsaw-lineage-24-open-source`（本地 `refs/los_warsaw_repo`，HEAD `ee5d19c`）。
- **GitHub Release 只有源码+补丁**：`warsaw-v1-20261214` 资产为 `warsaw-v1-20261214-source.tar.gz`（33.3 MB）+ `MANIFEST.sha256` + `LEGAL-REVIEW.md`，没有 ROM 镜像。
- 仓库文档说明可刷整包 **`warsaw-v2-20261215-flashable.zip`**（boot/init_boot/vendor_boot/dtbo/pvmfw/vbmeta/vbmeta_system/super + recovery + flash.bat/flash.sh）已打包，但“上传网盘后公示链接”；截至本轮检查，仓库、GitHub API、搜索引擎均未出现该网盘链接。
- 文档中的成品 OTA：`lineage-24.0-20261211-UNOFFICIAL-warsaw.zip`，4,126,990,363 字节，SHA-256 `7a1d1d00…46224e`，userdebug，`CP2A.260605.016 test-keys`，内置 KernelSU Next v3.4.2；只存在作者本地 WSL 构建目录。
- 刷机要点（来自 `FLASHING.md`）：设备无 fastbootd，必须 bootloader fastboot 直刷 7 件引导镜像 + `super.img`，`vbmeta` 裸刷不可加 disable flags，随后 `fastboot format userdata` + `fastboot format metadata`。
- 36 个平台补丁与 `patches/20261213/*.diff` 已 grep：**没有 NFC / eSE / TSM / NFC sepolicy 相关改动**（vendor 保留 `android.hardware.nqnfc-service.nxp`、`android.hardware.secure_element-service.qti`、NXP 配置与固件）。

## 2. LineageOS 24 NFC 栈核对

- `LineageOS/android_build`（lineage-24.0）`target/product/base_system.mk` L359：`RELEASE_PACKAGE_NFC_STACK=NfcNci` 时打包 `framework-nfc NfcNci`，否则 `com.android.nfcservices` APEX；`vendor_lineage` 未覆盖该标志。
- LineageOS 24 平台快照（`source/snapshot.xml` L365）使用 AOSP `platform/build/release` tag `android-17.0.0_r1`（commit `c85f4aeb…`）。VM 访问 googlesource 失败，未能直接读到该快照的 `flag_values.textproto`；但该 warsaw 设备树没有覆盖 NFC APK，按默认 AOSP/LOS 手机配置走 **平台 `NfcNci`**（`/system/priv-app/NfcNci/NfcNci.apk`，包名 `com.android.nfc`，`sharedUserId=android.uid.nfc`，`certificate: "platform"`）。**以真机 `pm path com.android.nfc` 为准**。
- 设备树 `device_warsaw` 保留 NXP AIDL HAL、`android.hardware.secure_element.ISecureElement/eSE1`、`vendor.nxp.nxpnfc_aidl.INxpNfc/default` 声明，`/odm/etc/libnfc-nci.conf`、`/odm/etc/libnfc-nxp.conf` 和 `libsn100u/220u/300u_fw.so` 在 proprietary-files 中，vendor 侧地基具备。

## 3. v0.3 对 LOS 24 的关键兼容改动

### 3.1 为什么必须重签：platform 签名与 `nfc` SELinux 域

- `NQNfcNci` 与 `MITSMClient` 的 manifest 都声明 `android:sharedUserId="android.uid.nfc"`，原签名均为 MIUI 证书（SHA-256 `c9009d01…`）。
- LineageOS 的 `seapp_contexts`（继承 AOSP）通过 `seinfo=platform` 把 `com.android.nfc` 放进 `nfc` 域；`seinfo` 由 `mac_permissions.xml` 按平台证书映射。原 MIUI 证书在 LOS 上拿不到 `seinfo=platform`，进程会落进普通 app 域，无法访问 NXP NFC HAL / eSE 节点。
- LOS 24 该构建是 **userdebug + test-keys**，平台证书即 AOSP `build/target/product/security/testkey`（SHA-256 `a40da80a59d170caa950cf15c18c454d47a39b26989d8b640ecd745ba71bf5dc`）。模块内 4 个 MIUI 签名的 APK 已用该 testkey 重签（v1+v2+v3）：
  - `NQNfcNci.apk`、`MITSMClient.apk`（共 `android.uid.nfc`，同证书）
  - `MINextpay.apk`、`MIpay.apk`（使用 `MITSMClient` 的 signature 级 `com.miui.tsmclient.permission.*`，必须同签）
- `UPTsmService.apk` 原签为 **China UnionPay**（SHA-256 `5f6b3d22…`），不参与 MIUI 共享 UID/签名链，保持原签。
- 若后续改用官方 release-key 签名或自建改了 `PRODUCT_DEFAULT_DEV_CERTIFICATE`，需把 `tools/prepare-los-v03.py` 里的 KEY/CERT 换为对应平台密钥后重跑。

### 3.2 bootclasspath 缺 `miui-framework` / `miuix` 的处理

- 反编译 `NQNfcNci` 显示大量 `miui.*` / `com.miui.*` / `miuix.*` 引用（`miui.os.Build`、`miui.util.HapticFeedbackUtil`、`miui.util.MiuiMultiDisplayTypeInfo`、`miui.securityspace.CrossUserUtils`、`com.miui.whetstone.*` 等）；`MITSMClient` 引用更多。
- LOS 的 `BOOTCLASSPATH` 没有这两个 jar。利用 `NQNfcNci` 强制 `uses-library com.xiaomi.nfc`、`MITSMClient` 可选加载同名共享库的机制，把 `miui-framework.jar`（4,931 类）与 `miuix.jar`（7,543 类）的 dex 分别装入 **`com.xiaomi.nfc.jar` 的 `classes2.dex` / `classes3.dex`**（`classes.dex` 为原 9 个 `com.xiaomi.nfc` 类；三者无重名类）。这样无需改 bootclasspath/zygote，应用类加载器即可解析 `miui.*` 与 `miuix.*`。
- 仍然保留原 `miui-framework.jar` / `miuix.jar` 在 `/system_ext/framework/`。

### 3.3 其他

- `module/post-fs-data.sh` 增补 `ro.miui.build.region=cn`（`Feature.isFelicaSupport()` 会读，避免误判 jp）。
- 新增 `tools/collect-los-nfc-logs.sh`：一键 adb 采集 LOS 上 NFC APK 路径/签名/HAL 服务/属性/dumpsys nfc/logcat。
- `tools/verify-module.py` 升级：校验 4 个 testkey APK、UPTsmService UnionPay 签名、3-dex 合并 jar、XML/路径。
- `module/module.prop` → `v0.3-los24-poc`，versionCode 3。

## 4. 真机测试步骤（拿到 ROM 后）

1. 根据 `FLASHING.md` 完整刷入 `warsaw-v2-20261215-flashable.zip`（会清空 data，先备份）；首次开机确认 LineageOS 24 版本与 KernelSU Next 可用。
2. 先不装模块，`adb shell pm path com.android.nfc`、`adb shell service list | grep -Ei 'nfc|secure_element'` 记录基线；并运行 `tools/collect-device-info.sh`。
3. 安装 `dist/redmi-mipay-aosp-poc-v0.3-los24-poc.zip`（KernelSU 模块），重启；确保 KernelSU 未卸载 `android.uid.nfc`、`com.miui.tsmclient`、`com.miui.nextpay`、`com.unionpay.tsmservice.mi`、`android.uid.system`。
4. 电脑运行 `bash tools/collect-los-nfc-logs.sh`，把输出发回。
5. 判定：
   - `pm path com.android.nfc` 必须是 `/system_ext/priv-app/NQNfcNci/NQNfcNci.apk`（若仍是 `/system/priv-app/NfcNci` 或 `/apex/...`，说明 `.replace` 没生效/走了 APEX）；
   - `dumpsys package com.android.nfc` 应显示 `sharedUserId=android.uid.nfc`、`userId=1027`、`signatures` 为 testkey（A40D…）；
   - 三个 HAL 服务在线；
   - logcat 无 `NoClassDefFoundError`、`ClassNotFoundException`、`avc: denied` 指向 `com.android.nfc` / nfc / secure_element。
6. 通过后再打开小米智能卡（`com.miui.tsmclient`）查看卡片，按 `PLAN.md` Phase 4 矩阵逐项测。

## 5. 风险与待确认

- `LineageOS 24` 的 `RELEASE_PACKAGE_NFC_STACK` 未从源码直接读到；若真机是 APEX，需改为停用 `/apex/com.android.nfcservices` 或修改 APEX 替换方案。
- `miui-framework.jar` 中类可能调用 HyperOS 专有服务（`HyperOSCustFeatureResolve`、`com.miui.whetstone.IPowerInsightPolicy` 等），部分调用有 try/catch，但 `PowerInsightReporter` 等路径可能抛异常/降级；需 logcat 验证。
- `MIpay` 未声明 `uses-library com.xiaomi.nfc`，其 UI 若直接引用 `miui.*` 类会 `NoClassDefFoundError`；首轮聚焦 `NQNfcNci` + `MITSMClient`。
- MIUI APK 资源可能引用 MIUI 框架资源属性；若启动/界面 inflate 失败，再评估带 MIUI 资源 overlay 或反编译修补。
- `com.miui.permission.ACCESS_ESE` 当前按 normal 声明，真机验证；不足则改 signature|privileged。
- 重签后 MIUI 证书校验的深度防御（若 APK 内部校验签名）可能失败；先真机验证，必要时只重签 manifest 共享需求最小的 APK 或 patch 校验逻辑。

## 6. 本轮产物

- `dist/redmi-mipay-aosp-poc-v0.3-los24-poc.zip`（约 127 MB）
- 修正 Phase 3 遗留的 Magisk 路径分层问题：`/system` 分区文件改为 `module/system/framework`、`module/system/etc/permissions`、`module/system/priv-app/NfcNci/.replace`（原误写成 `module/system/system/...`）；`/system_ext` 分区保持 `module/system/system_ext/...`。
- `tools/prepare-los-v03.py`、`tools/collect-los-nfc-logs.sh`、升级后的 `tools/verify-module.py`
- `module/README.md`、`PLAN.md`、`README.md` 更新