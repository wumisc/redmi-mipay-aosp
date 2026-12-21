# 开源项目调研：小米智能卡 / 小米钱包移植

> 调研时间：2026-12-16。结论基于对以下仓库源码/README 的实际拉取与 APK 清单解析。

## 一句话结论

**目前所有公开可用的“小米智能卡移植”项目，全部建立在 MIUI/HyperOS 体系之上**（xiaomi.eu、EEA、Global 版 HyperOS，或 MIUI 时代的 EU 版）。没有一个项目做过「纯 AOSP / LineageOS / PixelOS + 小米智能卡」的完整移植；LineageOS 社区也公认没有现成方案。

共同的底层依赖：

| 依赖 | 说明 | 为什么类原生没有 |
|---|---|---|
| `com.android.nfc`（小米版） | 小米对 AOSP NFC 服务做了大量改造（Nfc_st 甚至带 `miuixbasewidget`、`com.xiaomi.nfc`、`com.miui.nfc.permission.*`），MITSMClient 与它共享 UID `android.uid.nfc`，必须同签名 | 类原生里是 AOSP 版 `com.android.nfc`，包名相同但签名、内部接口、权限定义都不同 |
| `MITSMClient.apk`（`com.miui.tsmclient`） | 小米智能卡本体；`sharedUserId="android.uid.nfc"`；请求 `com.miui.permission.ACCESS_ESE`、`com.miui.nfc.permission.HCI_EVENT`，依赖 `micloud-sdk` 和 MIUI 框架类 | 权限在 MIUI 的 NFC 包里定义；MIUI 框架类（`miui.*`、`miuix.*`）在类原生 framework 里不存在 |
| `MINextpay.apk`（`com.miui.nextpay`） | 智能卡网页/支付组件 | 同上 |
| `UPTsmService.apk`（`com.unionpay.tsmservice.mi`） | 银联可信服务组件（Mi Pay / 银联卡） | 依赖小米版银联 addon 库 |
| 原厂 eSE applet + TEE TA + vendor | 交通卡/门卡真正运行的地方 | **类原生会保留**（红米刷类原生通常沿用原厂 vendor 分区，eSE/TEE 不随刷机丢失）——这是可行的唯一前提 |

## 仓库逐个分析

### 1. linusyang92/mipay-extract（已归档，400★）
- 作用：从 MIUI 国行卡刷包提取 `Mipay / NextPay / TSMClient / UPTsmService` 等，打包成卡刷 zip；支持 Windows/Linux/macOS。
- 适用：MIUI 9 时代，给国际版/EU 版补国行钱包。
- 可学：**提取清单与应用目录命名**（`mipay_apps="Mipay NextPay TSMClient UPTsmService"`）。已停止维护。
- 链接：https://github.com/linusyang92/mipay-extract

### 2. kooritea/mipay-extract（198★，GPL-3.0）
- 作用：linusyang92 的活跃分支，面向 MIUI 12/12.5+，只处理国行 ROM，带反编译修补与 `eufix-base` Magisk 模板。
- 可学：
  - `eufix-base/system.prop`：`ro.miui.region=CN`、`ro.miui.cust_variant=cn`、`ro.product.locale=zh-CN`、`ro.product.mod_device=` 等区域伪装属性。
  - `eufix-base/sepolicy.rule` 空模板、`post-fs-data.sh` / `service.sh` 结构。
- 链接：https://github.com/kooritea/mipay-extract

### 3. ysc3839/Mi6-MIPay-Systemless（小米 6 专用）
- 作用：小米 6 国际版用 Magisk 无系统化挂载国行钱包。`build.sh` 从 `system.img` 里提取 `app/Mipay app/NextPay app/TSMClient app/UPTsmService` 以及 `lib64/libentryexpro.so`、`lib64/libuptsmaddonmi.so`，并把 APK 内的同名库软链到 `/system/lib64`。
- 可学：**原生库提升到 `/system/lib64` 并软链**的挂载技巧；`ro.se.type=eSE,HCE,UICC`。
- 链接：https://github.com/ysc3839/Mi6-MIPay-Systemless
- 相关讨论：https://s.v2ex.com/t/521151

### 4. MinaMichita 的 MIUI EU 本地化项目（含小米钱包选项）
- 作用：MIUI EU 版恢复国行功能（小米钱包：公交卡、门卡、银联卡）。仅兼容 MIUI EU，CPU 限骁龙 arm64。
- 可学：模块安装脚本框架、权限处理、兼容性检测思路。
- 链接：https://blog.minamigo.moe/archives/184 ；工具箱开源于 https://github.com/MinaMichita/MiuiEULocalizationToolsBox

### 5. ReiAccept/MiPay4XiaomiEU（20★，2026-12 仍在更新）
- 作用：KernelSU 模块，给各种 HyperOS 魔改版装国行 NFC 服务（门卡/交通卡/车钥匙/银联）。从国行完整固件提取 `MINextpay MITSMClient UPTsmService MIUISuperMarket` 到 `module/system/app/`。
- 可学：
  - 自动化流水线（GitHub Actions）：`payload-dumper-go -p product` → `fsck.erofs product.img --extract=product` → 复制四个 app 目录 → 打包。
  - 明确写了“不同包里的组件其实一样，硬件差异在驱动层和固件层被封装”——类原生上恰好缺的就是驱动层之上的那层 MIUI 服务。
- 链接：https://github.com/ReiAccept/MiPay4XiaomiEU

### 6. StevenWin818/Magisk-Fix-MiPay（13★，2026-11 更新）
- 作用：HyperOS 3 EEA → 国行 NFC。挂载 `MINextpay / MITSMClient / UPTsmService`，用 `.replace` 干掉 `MITSMClientGlobal`。
- 可学（最有价值的一份）：
  - `customize.sh` 检查 `/data/data/com.miui.tsmclient` 所属 UID 是否为 **1027（android.uid.nfc）**，不是就清数据重建。
  - `service.sh`：`resetprop ro.vendor.se.type HCE,UICC,eSE`；等开机完成后修正 `double_click_power_key=mi_pay`。
  - `sepolicy.rule`：放行 `nfc` 域执行系统命令。
  - README 提醒：KernelSU 要关闭对 `android.uid.nfc`(1027)、`com.unionpay.tsmservice.mi`、`com.miui.nextpay`、`android.uid.system` 的“卸载模块”，否则这些进程看不到模块挂载的 APK，会崩溃或通知渲染失败。
- 注意：README 明确“仅适用于小米设备，且需运行基于 HyperOS 的系统”。
- 链接：https://github.com/StevenWin818/Magisk-Fix-MiPay

### 7. Dr-TSNG/MISmartCards（13★，Android 15+，小米 15 Ultra EEA 测试）
- 作用：给国际版/欧版小米开 NFC 模拟。模块内含：
  - `system/product/app/MITSMClient/`、`MINextPay/`
  - `system/system_ext/app/Nfc_st/`（**小米版 `com.android.nfc`，sharedUserId=android.uid.nfc，ST 芯片方案**）+ `Nfc_st.odex/.vdex`
  - `system/system_ext/lib64/libstnfc_nci_jni.so`，安装脚本把它软链进 `Nfc_st/lib/arm64/`
  - 安装 `com.mipay.wallet`（小米钱包）
- 可学：**“Nfc_st + libstnfc_nci_jni.so + MITSMClient” 三件套是一个整体**；模块用 Git LFS 存 APK（拉源码需 `git lfs`）。也说明小米的 NFC 栈跟芯片方案（ST）强绑定。
- 链接：https://github.com/Dr-TSNG/MISmartCards

### 8. 其他
- BolunHan/miui.eu.localization（30★）：MIUI EU 本地化，早期 `Mipay` 模块参考。https://github.com/BolunHan/miui.eu.localization
- 0xCLOVER 博客：国际版 MIUI 14 装小米钱包和交通卡，核心是 `service.d` 脚本改属性让“默认付款应用”出现入口。https://0xclover.com/2023/05/miui-wallet-in-global-roms/

## 对类原生移植的启示（拆解）

1. **APK 清单实测**（MITSMClient 26.01.06.1.f）：
   - `sharedUserId="android.uid.nfc"`，`uses-library="micloud-sdk"`
   - 权限含 `com.miui.permission.ACCESS_ESE`、`com.miui.nfc.permission.HCI_EVENT`、`com.miui.nfc.permission.SEND_HCI_EVENT`、`com.miui.securitycenter.permission.SYSTEM_PERMISSION_DECLARE`
   - 自带 `libentryexpro.so`、`libuptsmaddonmi.so`
   - 结论：不是“装上就能用”的普通 App，它必须和小米版 NFC 服务同 UID、同签名、共用权限。
2. **小米版 com.android.nfc 实测**（Nfc_st.apk）：包名 `com.android.nfc`、`sharedUserId=android.uid.nfc`，声明 `com.miui.nfc.permission.*`，引用 `com.st.android.nfc_extensions`、`com.xiaomi.nfc`、`miuixbasewidget`、`miuixstretchablewidget`。
   - 结论：在类原生上要让 MITSMClient 合法共享 UID，必须把 AOSP 的 `com.android.nfc` 整个换成小米版；而小米版又拖着一串 MIUI/米约控件库依赖。
3. **现有模块的宿命**：它们能工作，是因为 xiaomi.eu/EEA 底下本来就是 MIUI/HyperOS，`com.android.nfc`、`miui.*` 框架类、签名体系都在。类原生全部缺失。
4. **社区现状**：V2EX 上“小米刷 LineageOS 如何用 NFC 公交”的帖子，回复一致是没有方案，建议手环/超级 SIM。https://origin.v2ex.com/t/957925

## 可复用的工程经验（直接写进我们的模块骨架）

- 提取入口：`payload-dumper-go` + `fsck.erofs --extract`（erofs）或 `debugfs rdump`（ext4）。
- 组件清单：`MITSMClient`、`MINextPay`、`UPTsmService`，旧版叫 `TSMClient`、`NextPay`、`Mipay`。
- 挂载路径：`/system/product/app/<name>/<name>.apk`（Magisk 模块里是 `system/product/app/...`），旧版在 `/system/app`。
- 原生库：APK 内 `libentryexpro.so`、`libuptsmaddonmi.so` 可拷贝到 `/system/lib64` 再软链；`libstnfc_nci_jni.so` 放 `/system/system_ext/lib64` 并软链进 Nfc_st 的 `lib/arm64`。
- 关键属性：`ro.vendor.se.type=HCE,UICC,eSE`、`ro.se.type=eSE,HCE,UICC`、`ro.miui.region=CN`、`ro.miui.cust_variant=cn`、`ro.product.locale=zh-CN`。
- shared UID：`/data/data/com.miui.tsmclient` 必须是 UID 1027，否则清数据重建。
- KernelSU 注意：关闭对 `android.uid.nfc`、`com.unionpay.tsmservice.mi`、`com.miui.nextpay`、`android.uid.system` 的“卸载模块”。
- 双击电源键：`settings put system double_click_power_key mi_pay`；HyperOS 3 非 CN 区域有地区检测（可用 LSPosed 模块绕过，但那是 MIUI 框架里的 `MiInputShortcutFeature`，类原生无此机制）。