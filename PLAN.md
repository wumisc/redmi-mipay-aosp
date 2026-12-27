# 红米刷类原生后移植小米智能卡 · 历史执行计划 v0.4（全栈 + LOS 24 专项）

> 历史文档：v0.4 时期计划，当前状态与下一阶段计划请看 `README.md` 与 `NEXT_STAGE_PLAN.md`。

> 本计划面向：**红米（保留原厂 eSE / TEE / vendor）刷 PixelOS / crDroid / LineageOS 等类原生，恢复小米智能卡（交通卡 / 门禁卡）及整套小米账号 / 云服务**。
> 当前状态：**v0.4「完整小米服务栈 + 智能卡」模块已构建并通过静态自检**（尚未真机验证；当前无设备环境）。
> 参考路线：`ThenGB/pixelos17-muyu-fixes`（Xiaomi Pad 7 Pro PixelOS 17 的小米账号 + 云服务 + LSPosed/Zygisk 兼容层）+ `shuoYun114/poco-f5-mitsm-patch`（POCO F5 的 MITSMClient 兼容桩与 hook）+ 用户提供的 `942314336/warsaw-lineage-24-open-source`。
> 配套文件：`PHASE6_V04_FULLSTACK.md`（v0.4 刷入/验证手册）、`PHASE5_LOS_FLASH_TEST.md`（LOS 刷机步骤）、`RESEARCH.md`（开源项目调研）、`tools/`（脚本）、`module/`（KernelSU/Magisk 模块）。

## 设备档案（已确认）

| 项目 | 值 |
|---|---|
| 机型 | REDMI K90 至尊版（海外名 REDMI K90 Ultra），代号 **warsaw**，型号 M332BF |
| 平台 | 骁龙 8 至尊版（Snapdragon 8 Elite）+ 独显 D2，Android 17 |
| 当前系统 | HyperOS 4.0.11.0.XHPCNXM（国行稳定版，2026-11-30，Android 17） |
| 目标系统 | 类原生 Android 17（warsaw 已有第三方 PixelOS 17 包，2026-12-08 发布；LineageOS 官方暂未收录 warsaw） |
| Root 方案 | KernelSU + LSPosed |
| 待恢复功能 | 优先公交卡 / 门禁卡（Mi Pay 视情况） |
| 国行全量包 | `warsaw-ota_full-OS4.0.11.0.XHPCNXM-user-17.0-7f5037c949.zip`（9.02 GB） |
| NFC 芯片（已确认） | NXP SN100U / SN220U / SN300U（`libsn100u_fw.so` 等 + `sn100u_*.pnscr`），eSE 支持在 vendor |
| NFC 服务 APK（已确认） | `NQNfcNci.apk`（包名 `com.android.nfc`，versionName 17），位于 `/product/pangu/system/app/NQNfcNci/` |
| 钱包组件（已确认） | `/product/app/{MITSMClient,MINextpay,UPTsmService}` + `/product/data-app/MIpay`；MITSMClient 版本 `26.10.09.4.f`，与 NQNfcNci 同为 `android.uid.nfc`、同签 MIUI 证书 |

## 0. 结论先行

- **硬件地基还在**：刷类原生通常沿用原厂 vendor / TEE 固件，eSE 里的交通卡/门卡 applet 不会丢。这是能做 PoC 的前提。
- **软件栈缺三层**：类原生里没有 ① 小米版 `com.android.nfc`（与智能卡共享 `android.uid.nfc`、同签名）；② `com.miui.permission.ACCESS_ESE` 等 MIUI NFC 权限与接口；③ `miui.* / miuix.*` 框架类与 `micloud-sdk`。
- **现有开源模块全是 HyperOS/MIUI 专用**（MiPay4XiaomiEU、Magisk-Fix-MiPay、MISmartCards 等），它们能跑是因为底下是 MIUI；直接搬到类原生必炸。LineageOS 社区目前**没有公开成功案例**。
- **建议双轨**：先走路线 A 保证日常能用；路线 B 按 Gate 逐阶段做 PoC，**Gate 2 不过就止损**。

## 1. 两条路线

### 路线 A（保底，当天可用）

| 需求 | 类原生上的替代方案 | 备注 |
|---|---|---|
| 公交/地铁 | 实体交通联合卡 + 手机 NFC 贴卡充值（各城市官方 App / 支付宝 / 微信） | 公开标准，任何 NFC 手机可用 |
| 公交/地铁 | 小米手环 NFC 版 / 中国移动超级 SIM 卡 | 手环最省心，可把手机上的公交卡迁到穿戴 |
| 门禁 | 手环 / 实体卡；MIFARE Classic 类门禁在类原生上无解 | HCE 只支持 ISO-DEP（14443-4），模拟不了 Crypto1 |
| 银联闪付 | 云闪付 / 银行 App 的 HCE 手机闪付 | 受 Play Integrity 影响，需配 Tricky Store 等 |
| 不想折腾类原生 | 刷 **xiaomi.eu（HyperOS）** + 现成开源模块（MiPay4XiaomiEU / Magisk-Fix-MiPay） | 最接近“原厂体验”的稳妥解 |

### 路线 B（PoC，目标在类原生上恢复原小米智能卡）

架构：类原生 ROM + Magisk / KernelSU 模块（systemless，不写 /data，可随时卸载）

```
小米智能卡 APK（com.miui.tsmclient，sharedUserId=android.uid.nfc）
        │  需要同签名 + 同 UID
小米版 com.android.nfc（NXP 机型 NfcNci / ST 机型 Nfc_st）
        │  JNI / HAL
libstnfc_nci_jni.so / Nfc HAL（vendor 分区，原厂保留）
        │
eSE applet + 小米 TEE TA（原厂保留，刷机不丢）
        │
小米 TSM 云端（开卡 / 充值 / 移卡，校验小米账号 + 机型 + CPLC）
```

模块要带的东西（从同机型国行 HyperOS 全量包提取）：
1. `system/product/app/MITSMClient`、`MINextPay`、`UPTsmService`（旧版：`TSMClient`、`NextPay`、`Mipay`）
2. 小米版 `com.android.nfc`（`Nfc_st` 或 `NfcNci`）及其 `libstnfc_nci_jni.so` / odex / vdex，用于**替换 AOSP 的 `com.android.nfc`**
3. `libentryexpro.so`、`libuptsmaddonmi.so`（提到 `/system/lib64` 并软链）
4. 权限白名单 / sysconfig / overlay（国行同路径复制）
5. `sepolicy.rule` 放行 `nfc` 域访问 eSE / TEE 节点
6. `service.sh`：`resetprop ro.vendor.se.type HCE,UICC,eSE`、`ro.se.type=eSE,HCE,UICC` 等，按机型实测
7. 缺的 MIUI 框架类：Phase 2 评估（随模块带 jar / LSPosed 小补丁 / 反编译修补 APK 三选一）

## 2. 分阶段计划（含验证门槛）

### Phase 0 · 设备与 ROM 信息采集（约 10 分钟）

- 操作：手机 root 后（或 adb root / `su`），运行：
  ```sh
  sh tools/collect-device-info.sh > device-info.txt
  ```
  （用法：把脚本 push 到 `/data/local/tmp/`，`adb shell su -c "sh /data/local/tmp/collect-device-info.sh" > device-info.txt`；Termux 里 `su -c sh ...` 也行）
- 看什么：机型代号、SoC、`ro.hardware.nfc`（NXP 还是 ST）、当前 `com.android.nfc` 的 `sharedUser/signatures`、`/vendor` 是否原厂、`/dev/tee* /dev/ese* /dev/nq* /dev/st21*`、`ro.vendor.se.type`、有没有 `miui*.xml` 权限文件。
- **Gate 0**：目标类原生 ROM 保留原厂 vendor / firmware（红米类原生基本如此）；确认 NFC 芯片方案（决定用 NfcNci 还是 Nfc_st）。

### Phase 1 · 提取国行同版本 HyperOS 资产 —— ✅ 已完成

- 已按 `PHASE1_REPORT.md` 的方法用 HTTP Range 只拉取 `product / system / system_ext / vendor` 数据区间（约 6 GB 压缩数据），还原并解包三个 + product 共 4 个 erofs 镜像。
- 已提取 `MITSMClient / MINextpay / UPTsmService / MIpay / NQNfcNci` 与全部相关 jar、权限 XML，放到 `staging/module/system/` 并打入 `dist/redmi-mipay-aosp-poc-v0.1-poc.zip`。

### Phase 2 · 依赖清单与路线选型 —— ✅ Gate 2 有条件通过

- 实测（`PHASE1_REPORT.md` §4）：APK 自带 miuix 类与 NFC 原生库；外部缺失类很少——NQNfcNci 16 个、MITSMClient 13 个（其中 8 个 st 扩展类已在 `com.st.android.nfc_extensions_16.jar`，3 个在 `com.xiaomi.nfc.jar`，5 个在 `com.nxp.nfc.nq.jar`）；剩余约 8 个 `miui.*` / `com.miui.*` 系统类可用 `miui-framework.jar` 或桩/LSPosed 处理。
- 已知风险（Phase 3 处理）：① AOSP 自带 `com.android.nfc` 与国行 `NQNfcNci` 包名冲突，需替换/禁用；② `pangu` 目录 AOSP 不扫描，需挪到标准目录；③ 共享 uid 包要同签名（若改 manifest 则一起重签）；④ `ACCESS_ESE` 权限来源未在 XML 找到，需真机验证；⑤ 需确认 PixelOS 保留原厂 vendor NXP HAL。
- **Gate 2 结论**：继续 Phase 3，但先补充 PixelOS 17 的 NFC 栈对照与真机 Phase 0 采集。

### Phase 3 · 组装 Magisk / KernelSU 模块 —— ✅ v0.2-poc 已重排（待整包/真机验证）

- 对照结果见 `PHASE3_REPORT.md` §2：PixelOS 17 `packages/modules/Nfc` 默认 `RELEASE_PACKAGE_NFC_STACK=NfcNci`，`NfcNci` 是 platform 签名的 priv-app（`android.uid.nfc`），与 MIUI 证书的国行 `NQNfcNci` 同包名/同 shared UID 不能共存；AOSP 17 走 AIDL HAL `android.hardware.nfc.INfc/default` + `ISecureElement/eSE1` + `vendor.nxp.nxpnfc_aidl.INxpNfc/default`，warsaw LineageOS 24 设备树确认原厂 vendor 保留这些服务；配置搜索路径含 `/odm/etc/libnfc-nci.conf` 与 `/odm/etc/libnfc-nxp.conf`。
- 已重排：`NQNfcNci`、`MITSMClient` → `system/system_ext/priv-app/`；`MINextpay`、`UPTsmService`、`MIpay` → `system/system_ext/app/`；jar 与权限 XML 放 `/system_ext` 与 `/system` 标准路径；为 `com.android.nfc`/`com.miui.tsmclient` 生成 privapp allowlist；四类可能路径放 `.replace` 隐藏 AOSP `NfcNci`。
- 新脚本 `tools/stage-module-v2.py`、`tools/verify-module.py`；`bash tools/build-module.sh` 生成 `dist/redmi-mipay-aosp-poc-v0.2-poc.zip`（121 MB），自检 `[OK]`。
- 待验证：PixelOS 的 `pm path com.android.nfc` 是否在 APEX（`com.android.nfcservices`）；bootclasspath 缺 `miui-framework.jar`/`miuix.jar` 的 `NoClassDefFoundError`；`ACCESS_ESE` 按 normal 放行是否够；vendor HAL 服务是否都在；SELinux avc。详见 `PHASE3_REPORT.md` §4。
- 安装前：
  1. 备份 `/data/data/com.miui.tsmclient`（若存在）与现有卡片截图/交易记录；
  2. 确认 KernelSU 已关闭对 `android.uid.nfc`、`com.miui.tsmclient`、`com.miui.nextpay`、`com.unionpay.tsmservice.mi`、`android.uid.system` 的“卸载模块”；
  3. 模块覆盖了 AOSP 的 `com.android.nfc`，会改变 NFC 路由/标签行为，先确保能进 recovery 卸载。
- 回退：模块只挂载不写系统，卸载模块重启即恢复原状。

### Phase 3.5 · LineageOS 24（lOS）专项兼容 —— ✅ v0.3 已完成静态改造（待整包/真机）

- 目标仓库：`https://github.com/942314336/warsaw-lineage-24-open-source`（本地 `refs/los_warsaw_repo`）。其公开 Release 仅 `warsaw-v1-20261214-source.tar.gz`（源码+补丁），不含 ROM 镜像；v2 整包约 8 件镜像 + recovery + flash 脚本，已从酷安帖子 `https://www.coolapk.com/feed/75619617` 找到公开网盘：夸克 `https://pan.quark.cn/s/047c5288e573?pwd=6tXF`、百度 `https://pan.baidu.com/s/1Nji29K9Bv4yFafEnK8ybNQ?pwd=t4dz`、123 云盘 `https://1824997918.share.123pan.cn/123pan/aJ22jv-1JBKh?pwd=GI2f#`。文件 `warsaw-v2-20261215-flashable.zip`，size `4205857268` B，已核对网盘 `.sha256` 为 `b71cf88a3717f24a001eaaf9ae7aa9ad129c495c736abeb70ded4c1c857f8487`。刷机基线：设备原 `OS4.0.8.0.XHPCNXM`，设备树 `warsaw-20261027`；`lineage-24.0-20261211-UNOFFICIAL-warsaw.zip` 为 userdebug `test-keys`，内置 KernelSU Next v3.4.2；NFC 栈未做定制（默认 AOSP `NfcNci` 平台应用，非 APEX，源码 `base_system.mk` L359 判定；最终以真机 `pm path` 为准）；36 个平台补丁经 grep 未触及 NFC/eSE/SELinux。
- **v0.3 改动**（详见 `module/README.md`）：
  1. `NQNfcNci`、`MITSMClient`、`MINextpay`、`MIpay` 用 LOS 24 `build/target/product/security/testkey` 重签（证书 SHA-256 `a40da80a…`）。原因：`NQNfcNci`/`MITSMClient` 共用 `android.uid.nfc`，只有 platform 签名才会被 `mac_permissions.xml` 授予 `seinfo=platform` 并进入 `nfc` 域；`MIpay`/`MINextpay` 依赖 `MITSMClient` 的 signature 级权限必须同签。`UPTsmService` 保持原 China UnionPay 签名。
  2. `miui-framework.jar` + `miuix.jar` 的 dex 合并进 `com.xiaomi.nfc.jar`（classes2/classes3.dex），借 `uses-library com.xiaomi.nfc` 把 `miui.*`/`miuix.*` 类放进应用类加载器，绕开 LOS bootclasspath 缺失问题。
  3. `post-fs-data.sh` 补 `ro.miui.build.region=cn`；新增 `tools/collect-los-nfc-logs.sh`；`tools/verify-module.py` 校验 testkey/UnionPay 指纹与 3-dex jar。
- **Gate 3.5**：拿到可刷 LOS 整包 → 刷入 → 跑 `tools/collect-los-nfc-logs.sh`，确认 `pm path com.android.nfc` 指向模块里的 `/system_ext/priv-app/NQNfcNci/NQNfcNci.apk`、三个 HAL 服务在线、NFC 服务日志无 `NoClassDefFoundError`/`avc denied`。

### Phase 3.6 · v0.4 全栈移植（小米账号 + 云服务 + 智能卡 + 钱包）—— ✅ 静态构建完成，待真机

> 核心变化：从「只搬智能卡组件」升级为「把小米账号 / 云服务 / 智能卡 / 钱包这一整套搬过来」，对应 K100 Pro Max / muyu 的思路；所有二进制资产由 `tools/prepare-los-v04.py` 幂等生成，`tools/verify-module.py` 自检全部 `[OK]`。

**架构（从下到上）**

1. **ROM 身份伪装**：`system.prop` + `post-fs-data.sh` 用 `resetprop` 写入 `ro.mi.os.version.*=OS4.0.11.0.XHPCNXM`、`ro.miui.region=CN`、`ro.product.mod_device=warsaw`、`ro.vendor.se.type=HCE,UICC,eSE`、`ro.se.type=eSE,HCE,UICC`（永久生效，重启不丢）。
2. **小米服务组件**（模块 `system/system_ext` 只读 overlay，KernelSU 开机自动挂载）：
   - `/system_ext/priv-app/MIUIXiaomiAccountGlobal`（`com.xiaomi.account` R-26.09.28.01）
   - `/system_ext/priv-app/MIUICloudServiceGlobal`（`com.miui.cloudservice` 1.12.0.10.50）
   - `/system_ext/priv-app/MITSMClient`（`com.miui.tsmclient` 26.10.09.4.f，`sharedUserId=android.uid.nfc`）
   - `/system_ext/priv-app/NQNfcNci`（`com.android.nfc` v37，MIUI NXP 服务）
   - `/system_ext/app/{MINextpay, MIpay, UPTsmService}`
   - `/system_ext/framework/{miui-framework.jar, miuix.jar, micloud-sdk.jar, com.xiaomi.nfc.jar}`、权限 XML、`MuyuMiCloudPerms.apk`
3. **签名统一**：LOS 24 的 `NfcNciApex` 由 `build/target/product/security/nfc` 签名（`NfcNci` 非 APEX 才是 platform）；`com.android.nfc` 与 `com.miui.tsmclient` 共用 `android.uid.nfc`，因此 NQNfcNci / MITSMClient / MINextpay / MIpay 以及 Xiaomi Account / Cloud **全部用 nfc 证书重签**（`fae9122a…`）；UPTsmService 保持银联原签。v0.3 的 testkey 重签已废弃。
4. **共享库 dex 合并**：`com.xiaomi.nfc.jar` = `com.xiaomi.nfc` + `miui-framework.jar`（1 dex）+ `miuix.jar`（**classes.dex + classes2.dex，共 2 dex**），合计 4 个 dex；NQNfcNci 通过 `uses-library com.xiaomi.nfc` 拿到 `miui.*` / `miuix.*` 类。
5. **LSPosed 兼容模块 `io.github.wumisc.xiaomiport`（v0.4）**：
   - 目标作用域：`com.xiaomi.account`、`com.miui.cloudservice`、`com.miui.tsmclient`、`com.mipay.wallet`、`com.miui.nextpay`、`com.android.nfc`；
   - 把 `miui-compat-fix.jar`（模块 APK 同字节）的 dex element **前插**到目标 ClassLoader 的 `pathList.dexElements`。这是 `ThenGB/pixelos17-muyu-fixes` 验证过的关键点：小米账号 APK 自带 `com.xiaomi.account.utils.MiuiIntent`，只改 parent 遮不住，必须前插；同时把 `miui-framework` / `miuix` / `micloud-sdk` / `com.xiaomi.nfc` / `com.nxp.nfc.nq` 等塞进 parent 兜底；
   - 兼容桩源码 `lsposed-src/compat-src` 合并 POCO 与 muyu 的桩类（`miui.os.Build` 按 warsaw 写死：DEVICE/PRODUCT=warsaw、MODEL=M332BF、BOARD=sun、IS_HONGMI=true、getMiUiVersionCode=4 等；`MiuiIntent`/`MiuiSettings`/`android.provider.MiuiSettings` 等）；
   - TSM 专项 hook（按 warsaw MITSMClient 26.10.09.4.f 反编译结果，不照搬 POCO 旧混淆名）：`DeviceInfoImpl.getDeviceId`（空则 `vaid_<ANDROID_ID>`）、`getDeviceModel`→`warsaw`、`CardInfo.getDeviceInfo`（匿名 `CardInfo$2` 替换为 `DeviceInfoImpl`）、`com.miui.tsmclient.util.o4.{d,f,g}` 与 `t5.d.{a,b,c,d}`（STABLE / `OS4.0.11.0.XHPCNXM`）。其余目标包只做类探针日志，等真机日志再补。
6. **NFC 服务替换**：LOS 24 默认编 `com.android.nfcservices` APEX（`NfcNciApex`，nfc 证书）。`post-fs-data.sh` 检测 `/apex/com.android.nfcservices`：
   - 找到 APEX 内 APK → `mount --bind` 覆盖为模块的 `NQNfcNci.apk`；
   - `mount -t overlay` 把模块 `nfc_libs/arm64`（NQNfcNci 自带 32 个 native 库）叠到 `/apex/com.android.nfcservices/lib64`；
   - 成功时隐藏普通 `NQNfcNci` 目录，避免重复包名；APEX 不存在或 bind 失败则走 system_ext 普通应用路径（并 bind 空目录隐藏 AOSP NfcNci）。
7. **首次开机自动化（`service.sh`，幂等）**：等待 `sys.boot_completed` → 未装 `MuyuMiCloudPerms` 才装 → 未装 LSPosed 模块才 `pm install` 并提示去 LSPosed 管理器启用 → Account/Cloud 未 `forceQueryable` 才 `pm install -r --force-queryable` → 批量 grant runtime 权限 + `SYSTEM_ALERT_WINDOW` + Doze 白名单 → 关键包 `pm path` 写入 `/data/adb/redmi-mipay-aosp-v04.log`。

**新增产物（v0.4）**

- `lsposed-src/`：`XposedInit.java`、`SettingsActivity.java`、`AndroidManifest.xml`、`api-stubs/`、`compile-stubs-src/`、`compat-src/`
- `tools/prepare-los-v04.py`（幂等构建全部资产 + 编译 LSPosed APK）、`tools/verify-module.py`（v0.4 自检，已通过）
- `module/post-fs-data.sh`（system_ext overlay + APEX 替换 + 隐藏 AOSP NFC + resetprop）、`module/service.sh`、`module/customize.sh`、`module/system.prop`、`module/module.prop`
- 已打包：`dist/redmi-mipay-aosp-poc-v0.4-fullstack-los24-poc.zip`（159 MB，sha256 `dd90bd12…`）

**仍需真机验证的 Gate 3.6**

- `pm path com.android.nfc` 是否指向 APEX 内被 bind 的 NQNfcNci（或普通 `/system_ext/priv-app/NQNfcNci`）；APEX bind/overlay 是否被 KernelSU 允许；PMS 是否接受 APEX 内替换后的同签名 APK。
- NQNfcNci / MITSMClient 在 `android.uid.nfc` 下无签名冲突、无 `NoClassDefFoundError`。
- Xiaomi Account / Cloud 能扫描、登录，`--force-queryable` 生效；LSPosed 能勾选 6 个作用域，`pathList.dexElements` 前插日志出现。
- TSM 的 `DeviceInfoImpl` / `CardInfo` hook 日志出现，开卡/充值请求不被服务端以机型/版本拒绝；公交卡 / 门禁卡实测。

### Phase 4 · 验证矩阵

逐项测，每项都留 logcat：

| 用例 | 怎么看 | 通过标准 |
|---|---|---|
| 系统识别三件套 | `pm path com.miui.tsmclient`、`dumpsys package com.miui.tsmclient \| grep -E "userId\|sharedUser\|signatures"` | 路径在 `/product/app/...`，未报签名冲突（`INSTALL_FAILED_SHARED_USER_INCOMPATIBLE`） |
| NFC 服务存活 | `logcat -b all \| grep -iE "NfcService\|Nfc_st\|tsmclient\|ese\|spay"` | 无 `NoClassDefFoundError` / `ClassNotFoundException` / `avc denied` |
| 小米钱包登录 | 打开“小米钱包”登录小米账号 | 能登录并看到卡片入口 |
| 公交卡 | 查看/迁移卡片 → 开卡或充值 → 闸机刷卡 | 至少一张交通卡能充值 + 刷卡成功 |
| 门禁卡 | 模拟实体门卡 → 门禁刷开 | 模拟数据能写入 eSE 并刷开 |
| 双击电源键 | 设置 → 双击电源键 = 小米钱包（`settings put system double_click_power_key mi_pay`） | 双击能调出刷卡页（类原生可能没有该框架入口，属可选项） |
| 稳定性 | 重启 3 次 + 灭屏 1 小时后刷卡 | 不丢卡、NFC 不崩 |

失败定位顺序：APK 是否被系统扫描到 → shared UID / 签名是否匹配 → MIUI 类缺失（NoClassDefFoundError）→ 权限 / SELinux（avc denied）→ TEE / eSE 节点 → TSM 服务端拒绝。

- **Gate 4**：公交卡刷卡成功 + 重启稳定 → 才算 PoC 成功。

## 3. 风险清单

- **小米账号 / TSM 风控**：非 MIUI 环境的开卡/移卡请求可能被拒；别拿唯一一张余额卡直接试，先开一张新卡或用可回退的小额卡。
- **卡数据在 eSE**：刷机不丢，但不要做任何“清 eSE / 格式化安全区”的操作。
- **银行卡 / Mi Pay**：实名 + 风控 + 合规风险高，类原生上不建议作为主攻目标。
- **NFC 其他功能受影响**：替换 `com.android.nfc` 后，NFC 标签读取等类原生功能可能异常。
- **机型/版本差异**：NXP vs ST 芯片、HyperOS 1/2/3 的 MITSMClient 版本差异大，务必用同机型同大版本国行包提取。
- **OTA / 系统升级**：升级类原生 ROM 后需重新验证模块；小米钱包 APK 升级后也要重测。
- **法律/ToS**：组件版权归小米，仅限个人学习研究，不要分发提取的 APK。

## 4. 输入状态

- ✅ 机型：Redmi K90 至尊版（warsaw），HyperOS 4.0.11.0.XHPCNXM
- ✅ Android 17
- ✅ Root：KernelSU + LSPosed
- ✅ 已用 PixelOS 17 NFC 模块源码 + warsaw LineageOS 24 设备树核对 AOSP 路径/签名/HAL/配置路径（`PHASE3_REPORT.md`）
- ✅ 已从酷安帖子拿到 3 个网盘链接并核对 v2 整包 SHA-256（`b71cf88a…`，4,205,857,268 B）；网盘大文件下载受限：夸克网页/API 对普通账号返回 `23018 download file size limit`（转存提示容量不足），123 云盘网页下载需扫码付费（未绕过），百度网盘需登录/客户端；**仍未把 3.9G 整包落到本机**
- ✅ v0.4 全栈模块已静态构建并自检通过（见 `PHASE6_V04_FULLSTACK.md`）；**尚未在真机运行**
- ⬜ **当前卡点**：需你从夸克 App / 百度网盘 App / 123 云盘客户端下载 `warsaw-v2-20261215-flashable.zip` 并在 K90 至尊版上刷入 LOS 24，然后刷 v0.4 模块 + 在 LSPosed 管理器启用模块并勾选 6 个作用域
- ⬜ 待补：刷 LOS + v0.4 后跑 `tools/collect-los-nfc-logs.sh`、`tools/collect-device-info.sh`，以及 `/data/adb/redmi-mipay-aosp-v04.log` 和 NFC/账号/钱包的 logcat

## 5. 参考

详见 `RESEARCH.md`。核心可学习项目：ReiAccept/MiPay4XiaomiEU、StevenWin818/Magisk-Fix-MiPay、Dr-TSNG/MISmartCards、kooritea/mipay-extract、ysc3839/Mi6-MIPay-Systemless。