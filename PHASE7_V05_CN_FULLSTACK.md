# v0.5.0 国内版全栈（CN 账号 / 云服务 / 云盘 / 相册 / 钱包 / 智能卡）

> 目标设备：类原生 Android 17（Project Infinity-X 4.3 / LineageOS 24 基线，xaga / 22041216C，KernelSU，内核 5.10.275）
> 产物：`dist/redmi-mipay-aosp-poc-v0.5.0-cn-fullstack-los24.zip`（约 265 MB，完整包，直接覆盖 v0.4.5）

## 1. 本版替换内容

| 包名 | 模块路径 | 版本 | 签名 |
|---|---|---|---|
| `com.xiaomi.account` | `system_ext/priv-app/MIUIXiaomiAccount/MIUIXiaomiAccount.apk` | R-26.01.30.00（国内站点包） | Lineage `nfc` 重签 |
| `com.miui.cloudservice` | `system_ext/priv-app/MIUICloudService/MIUICloudService.apk` | 1.12.0.10.70（CN，仅国行源） | Lineage `nfc` 重签 |
| `com.miui.gallery` | `system_ext/priv-app/MiuiGallery/MiuiGallery.apk` | 4.3.1.21（CN 经典 Java 版） | Lineage `nfc` 重签 |
| `com.miui.newmidrive` | `system_ext/app/MiDrive/MiDrive.apk` | 1.12.0.9.12（CN，仅国行源） | Lineage `nfc` 重签 |
| `com.miui.tsmclient` | `system_ext/priv-app/MITSMClient/MITSMClient.apk` | 26.12.15.403.f | Lineage `nfc` 重签 |
| `com.mipay.wallet` | `system_ext/app/MIpay/MIpay.apk` | 6.117.0.5812.2761 | 小米原签（钱包校验签名 MD5，禁止重签） |
| `com.miui.nextpay` | `system_ext/app/MINextpay/MINextpay.apk` | 26.12.10.403 | 小米原签 |
| `com.unionpay.tsmservice.mi` | `system_ext/app/UPTsmService/UPTsmService.apk` | 沿用 | 银联原签 |

旧版 Global 路径 `MIUIXiaomiAccountGlobal` / `MIUICloudServiceGlobal` 已删除；`post-fs-data.sh` 和 `customize.sh` 也会清理旧目录，避免同包名双 APK。

## 2. 为 CN 云同步新增的配置

- `system/system_ext/etc/permissions/privapp-permissions-com.miui.gallery.xml` / `...com.miui.newmidrive.xml`：从 APK 清单全量生成（相册 81 项、云盘 31 项）。
- `privapp-permissions-com.xiaomi.account.xml`（59 项）/ `com.miui.cloudservice.xml`（102 项）/ `mitsmclient.xml`（55 项）：按新 CN APK 重新生成，覆盖 CN 新增权限。
- `system/etc/sysconfig/config-xiaomi-cn-sync.xml`：账号/云服务/相册/云盘 hidden-api 白名单 + Doze 电源白名单。
- `system/etc/sysconfig/config-com.miui.gallery.xml`：相册 sysconfig。
- `system/etc/default-permissions/default-permissions-com.miui.gallery.xml`：首次开机默认授予相册媒体/存储/通知权限。
- `service.sh` 启动后为相册/云盘补充授予 `READ/WRITE_EXTERNAL_STORAGE`、`READ_MEDIA_*`、`POST_NOTIFICATIONS`、定位、联系人、`MANAGE_EXTERNAL_STORAGE` appop 与 Doze 白名单，并对四个 CN 组件执行 `--force-queryable` 检查/重装。

## 3. LSPosed 兼容层（`io.github.wumisc.xiaomiport` v0.5）

- 作用域新增 `com.miui.gallery`、`com.miui.newmidrive`（共 8 项）。
- **移除 `miuix.jar` 的 parent 注入**：v0.4.2 已确认 `miuix.jar` 自带 0x66 资源常量的 `androidx.startup` 会遮蔽应用自身 0x7f 版本导致启动崩溃；静态分析显示新版 CN 组件对 miuix 独有类需求为 0。
- 新增两个最小兼容桩：
  - `miui.cloud.XiaomiAccountManager.getSnsAccessToken()` 返回 `null`（CloudService 1.12.0.10.70 的非关键 SNS 路径）。
  - `com.xiaomi.milab.hdr.HdrRender` 透传 Bitmap（MiDrive HDR 图片渲染兜底）。
- `service.sh` 不再只判断“已安装”，而是比对 `versionName=0.5` 自动升级旧版 LSPosed 模块 APK；安装命令改为 `pm install -r --user 0`。

## 4. 真机步骤（设备重新连接后）

1. KernelSU 管理器刷入 **完整包** `redmi-mipay-aosp-poc-v0.5.0-cn-fullstack-los24.zip`（不要用 v0.4.5 增量规则套用；本版是完整包）。
2. 重启，等待开机完成，查看 `/data/adb/redmi-mipay-aosp-v04.log`：
   - `LSPosed module installed/updated ... -> 0.5`
   - `pm path com.xiaomi.account` 指向 `/system_ext/priv-app/MIUIXiaomiAccount/MIUIXiaomiAccount.apk`
   - `pm path com.miui.gallery` 指向 `/system_ext/priv-app/MiuiGallery/MiuiGallery.apk`，`com.miui.newmidrive` 指向 `/system_ext/app/MiDrive/MiDrive.apk`。
3. 打开 LSPosed 管理器 → 启用「小米服务栈兼容模块」并勾选 8 个作用域（账号、云服务、相册、云盘、智能卡、钱包、Nextpay、NFC）；随后再重启一次。
4. 先登录小米账号（确认界面为国内账号登录页、无 Google 登录选项、无“网络不可用”），再打开相册/云盘开启云同步，最后测钱包/智能卡。
5. 若相册/云盘未自动获得权限，可在设置中手动给相册“照片和视频/所有文件访问/通知”，云盘“所有文件访问/通知”。

## 5. 已知限制 / 待真机验证

- **尚未真机验证**：本版在 VM 离线环境构建，签名/路径/XML/脚本静态检查全部通过（`tools/verify-module.py` 输出 `[OK]`），但登录页、云同步、钱包启动仍需真机实测日志确认。
- **Gallery 版本选择**：`MiuiGallery-5.4.3.14-1211-cn.apk` 为 HyperOS Flutter 新架构（`hasCode=false`，无 dex，依赖 `hyperos.rustruntime.v3` 与 HyperOS Flutter/Media 原生库），无法直接移植；本版使用经典 Java 架构 `4.3.1.21-cn`（含 4 个 dex，仅必需 `micloud-sdk`）。5.4.3.14 原包保留在 `refs/cn_stack/` 备查。
- **Account 版本来源**：`XiaomiAccount-R-26.01.30.00-87g.apk` 来自国内应用站，已验证小米原签与 Manifest，但未能从 CN OTA 再交叉核对版本号；若真机出现账号组件服务异常，可继续从 CN OTA `system_ext` 精确提取 `MIUIXiaomiAccount` 替换。
- **NFC HIDL→AIDL 关键卡点仍在**：v0.4.5 的 NQNfcNci / APEX 方案原样保留，但 xaga vendor NFC 为 AIDL-only，`NfcAdaptation::InitializeHalDeviceContext: INfc::getService()` 卡死与 `vendor.nxp.hardware.nfc::INqNfc` SELinux 拒绝尚未解决，智能卡 NFC 刷卡可能仍不可用；需真机 logcat/hwservice 排查。
- `com.xiaomi.account.privacy_data.*` 一组 Getter 类未在 AOSP classpath 中，当前未加桩（仅在运行时真正调用时才会触发 `NoClassDefFoundError`）；若日志出现该异常，再补最小桩。
