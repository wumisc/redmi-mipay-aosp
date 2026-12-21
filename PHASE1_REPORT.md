# Phase 1 / Phase 2 执行报告 · warsaw（Redmi K90 至尊版）HyperOS 4.0.11.0.XHPCNXM

> 执行时间：2026-12-16 · 环境：云主机（无真机）
> 输入：`warsaw-ota_full-OS4.0.11.0.XHPCNXM-user-17.0-7f5037c949.zip`（国行全量包，9,017,656,722 字节）
> 产物：`staging/module/system/`（232 MB）、`dist/redmi-mipay-aosp-poc-v0.1-poc.zip`（136 MB）、`ANALYSIS.md`

## 1. 执行方式（可复现）

完整包 9.02 GB 下载被 CDN 限速，改为**只取需要的分区区间**：

1. 取 zip 末尾/本地头，确认 `payload.bin` 在 zip 内偏移 **4992**，未压缩存储。
2. 从已下前缀解析 `payload.bin` 头部（`CrAU` v2，manifest 329,859 字节，签名 267 字节，数据区起点 335,142）。
3. 解析 `DeltaArchiveManifest`，得到各分区数据区间：
   - `product`: payload 2,749,767,195 – 6,952,102,731（压缩数据 4.20 GB）
   - `system`: 6,978,376,172 – 6,999,908,659（数据 0.72 GB）
   - `system_ext`: 7,712,402,387 – 8,276,664,870（数据 0.56 GB）
   - `vendor`: 8,279,171,442 – 8,820,161,119（数据 0.54 GB）
4. `tools/fetch_payload_range.py` 按区间 HTTP Range 拉取并写入稀疏 `payload.bin`，`payload-dumper-go -p product,system_ext,system,vendor` 还原镜像，`erofs-utils 1.8.2 fsck.erofs --extract=` 解包（系统自带 1.4 不支持目录解包，源码编译了新版本）。

## 2. 硬件结论（来自 vendor / 解包文件）

| 项目 | 结论 | 证据 |
|---|---|---|
| 设备代号 | **warsaw** | 固件文件名、`product/etc/build.prop` 里的 `ro.build.host=pangu-build-component-system-...` |
| Android | **17（SDK 37）** | `system/system/build.prop`: `ro.build.version.release=17`, `sdk=37` |
| NFC 芯片 | **NXP SN 系列（SN100U / SN220U / SN300U）**，不是 ST | `vendor/lib64/libsn100u_fw.so`、`libsn220u_fw.so`、`libsn300u_fw.so`；`vendor/etc/libnfc-SN220_*.conf`、`sn100u_*.pnscr`；NQNfcNci 自带 `libsn100nfc-nci.so`、`vendor.nxp.hardware.nfc@1.0/1.1/2.0.so`、`vendor.nxp.nxpnfc_aidl-V1-ndk.so` |
| eSE / OMAPI | 有 eSE 支持 | `vendor/etc/permissions/android.hardware.se.omapi.ese.xml`、`vendor/lib64/libGPQeSE.so`、`libesesbprovision.so` |
| NFC 服务 APK | **`NQNfcNci.apk` 放在 `/product/pangu/system/app/NQNfcNci/`**（HyperOS 4 新容器 pangu） | 包名 `com.android.nfc`，versionName 17，targetSdk 37 |
| 钱包组件位置 | 全在 `/product`：`product/app/{MITSMClient,MINextpay,UPTsmService}`、`product/data-app/MIpay` | 见下表 |

> 注：`pangu` 是 HyperOS 4 新增的目录结构（`/product/pangu/system/{app,priv-app,framework,etc}`）。**AOSP 的 PackageManager 不会扫描 `/product/pangu/...`**，移植时要改放到标准扫描目录（或确认 PixelOS 的 NFC 路径后覆盖），这是 Phase 3 的第一个改动点。

## 3. 提取到的核心组件（全部来自国行 4.0.11 包）

| 组件 | 路径（staging 内） | 包名 | 版本 | sharedUserId | 签名 |
|---|---|---|---|---|---|
| 小米智能卡 | `product/app/MITSMClient/MITSMClient.apk`（32.8 MB） | `com.miui.tsmclient` | 26.10.09.4.f (4230) | `android.uid.nfc` | MIUI 证书 `C9:00:9D:01:...:90:25`（CN=MIUI, O=Xiaomi） |
| 小米 NFC 服务 | `product/pangu/system/app/NQNfcNci/NQNfcNci.apk`（18.1 MB） | `com.android.nfc` | 17 (37) | `android.uid.nfc` | 同上（同一张证书） |
| 支付网页组件 | `product/app/MINextpay/MINextpay.apk`（14.5 MB） | `com.miui.nextpay` | 26.08.17.4 (4175) | - | 未单独核对 |
| 银联 TSM | `product/app/UPTsmService/UPTsmService.apk`（24.1 MB） | `com.unionpay.tsmservice.mi` | 01.00.57 | - | 未单独核对 |
| 小米钱包 | `product/data-app/MIpay/MIpay.apk`（115.3 MB） | `com.mipay.wallet` | 6.110.0.5679.2731 | - | 未单独核对 |

配套 jar / 权限（已一并复制进 staging）：

- `system_ext/framework/com.xiaomi.nfc.jar`、`com.nxp.nfc.nq.jar`、`com.st.android.nfc_extensions_16.jar`、`miui-framework.jar`（7.5 MB）、`miuix.jar`（9.4 MB）
- `system/system/framework/com.android.nfc_extras.jar`、`product/pangu/system/framework/com.tms.nfc.jar`
- 权限 XML：`com.xiaomi.nfc.xml`、`com.nxp.nfc.nq.xml`、`com.st.android.nfc_extensions(_16).xml`、`com.android.nfc_extras.xml`、`pangu` 下的 `com.tms.nfc.xml` / `privapp-permissions-pangu.xml` / `signature-permission-pangu.xml`

## 4. Phase 2 静态依赖扫描（Gate 2 依据）

方法：androguard 取每个 APK 的全量 dex，统计「引用了但 APK 自身没定义」的类（外部缺失类）。

### NQNfcNci.apk（com.android.nfc，小米版）
- 自身定义 2939 个类，其中 **miuix.* 880 个（自带，不依赖外部 miuix.jar）**。
- 外部缺失类仅 16 个：
  - `Lmiui/os/Build;`、`Lmiui/util/HapticFeedbackUtil;`、`Lmiui/util/MiuiMultiDisplayTypeInfo;`（3）
  - `Lcom/miui/misight/{MiEvent,MiSight}`、`Lcom/miui/whetstone/{IPowerInsightPolicy,IWhetstoneActivityManager...}`（5）
  - `Lcom/xiaomi/nfc/*`（3，来自 `com.xiaomi.nfc.jar`，已有）
  - `Lcom/nxp/nfc/*`（5，来自 `com.nxp.nfc.nq.jar`，已有）
- 自带全部 NFC 原生库（`libsn100nfc-nci.so`、`libsn100nfc_nci_jni.so`、`vendor.nxp.hardware.nfc@1.0/1.1/2.0.so`、`vendor.nxp.nxpnfc_aidl-V1-ndk.so`、`android.hardware.nfc@1.x.so` 等），不依赖 `/vendor` 里额外的 JNI 封装。
- 声明的权限：`com.miui.nfc.permission.HCI_EVENT`、`com.miui.nfc.permission.SEND_HCI_EVENT`；使用的 `com.miui.permission.ACCESS_ESE` 在 system/system_ext 的 XML 与 framework-res 里没找到定义（预计在 MIUI 的 framework 资源/其他系统包里，需真机验证或自建同名权限）。

### MITSMClient.apk（com.miui.tsmclient）
- 自身定义 8882 个类，其中 miuix.* 394、com.miui.* 1075（自带）。
- 外部缺失类仅 13 个：`Lmiui/securityspace/CrossUserUtils;`、`Lmiui/util/HapticFeedbackUtil;`（2）、`Lcom/xiaomi/accountsdk/activate/*`、`MimotionUtils`（3）、`Lcom/st/android/nfc_extensions_16/*`（8，来自 `com.st.android.nfc_extensions_16.jar`，已有）。
- 自带 `libentryexpro.so`、`libuptsmaddonmi.so`。
- 声明的 uses-library：`com.android.nfc_extras`、`com.xiaomi.nfc`、`com.tms.nfc`、`com.nxp.nfc.nq`、`com.st.android.nfc_extensions_16`、`micloud-sdk` 等。
- 请求权限包含 `com.miui.permission.ACCESS_ESE`、`com.miui.nfc.permission.HCI_EVENT`。
- 关键权限/组件：`TsmClientService`、`NfcEventMonitorService`、`TSMProvider` 等。

### MINextpay.apk（com.miui.nextpay）
- 外部缺失 33 个类：`Lmiui/accounts/*`、`Lmiui/cloud/sync/*` 等 31 个 miui 类（部分在 `miui-framework.jar`，其余属小米云同步/账号 SDK），另有 `ActivateManager`、`MimotionUtils` 2 个。`MimotionUtils` 在 miui-framework.jar / miuix.jar 中都存在。

### UPTsmService.apk
- 无外部 miui/miuix 依赖（仅自带 tsmclientsdk）。

### miui-framework.jar 覆盖情况
- 用字符串检索确认 `classes.dex` 内存在：`Lmiui/os/Build;`、`Lmiui/util/HapticFeedbackUtil;`、`Lmiui/util/MiuiMultiDisplayTypeInfo;`、`Lmiui/securityspace/CrossUserUtils;`、`Lmiui/accounts/ExtraAccountManager;`、`MimotionUtils`。

## 5. Gate 2 结论

**有条件通过（值得继续 Phase 3）。**

- 好消息：所有组件都是「自带 miuix 类 + 自带 so」的厚 APK，外部缺类非常少（NQNfcNci 16 个、MITSMClient 13 个）；所需的 nfc/nxp/st/tms 扩展 jar 全部能从国行包里拿到。
- 剩余缺口（Phase 3 必须处理）：
  1. **AOSP 侧 NFC 服务冲突**：PixelOS 17 自带 AOSP 版 `com.android.nfc`，与国行 `NQNfcNci` 包名相同、签名不同、共享 uid 不同。需要确认 PixelOS 里它的位置和签名，然后决定「覆盖 + 重签共享 uid 包」还是「禁用 AOSP NFC + 挂载国行 NFC」。
  2. **pangu 路径不通用**：`NQNfcNci` 需从 `/product/pangu/system/app/...` 挪到 AOSP 会扫描的目录（如 `/system/system_ext/app/NfcNci/`），否则 PackageManager 根本看不到。
  3. **签名与 shared uid**：国行 `MITSMClient`、`NQNfcNci` 同签 MIUI 证书；若为了改 manifest（加 uses-library / 权限）而重签，必须把所有共享 `android.uid.nfc` 的包用同一把 key 重签。
  4. **少量 MIUI 系统 API**：`com.miui.misight.*`、`com.miui.whetstone.*`、`miui.os.Build` 等 5–8 个类 AOSP 没有。可用 LSPosed hook 或桩类（把 `miui-framework.jar` 以 `<uses-library>` 方式加载，或直接做空实现）绕过。
  5. **ACCESS_ESE 等权限**：未在解包的权限 XML 中找到定义，需真机验证 `checkPermission` 行为；必要时自建声明同名权限的系统包，或 LSPosed hook 权限检查。
  6. **NFC HAL 接口**：NQNfcNci 自带 `vendor.nxp.hardware.nfc@1.x` 与 AIDL 客户端；PixelOS 是否保留原厂 `vendor`/`odm` 的 NXP HAL 服务是成败关键（Phase 0 采集脚本会确认）。

## 6. 下一步

1. 需要你提供目标 PixelOS 17 for warsaw 的刷机包（或确认其 NFC 路径 / 是否保留原厂 vendor）；我可以在云主机继续拆它的 `com.android.nfc` 位置、签名和 HAL 接口做对照。
2. 你按 `README.md` 在手机上跑 Phase 0 采集脚本，确认类原生下 vendor 属性与 `/dev` 节点。
3. 我在模块里落地 Phase 3 的路径与权限改造，再进入真机测试（Phase 4）。