# Redmi MiPay on AOSP · v1.1.0「Athens 致敬版 + HyperOS per-app identity + 快捷刷卡」

面向 **xaga / Redmi Note 11T Pro+（22041216C）**、Project Infinity-X 4.3（Android 17 / LineageOS 24 基线）、KernelSU。
基于国行 HyperOS 4 资产：小米账号、小米云服务、小米云盘、小米相册、小米钱包、小米智能卡（交通卡/门禁卡）。
v0.8.1 全栈基线已在真机验证；v0.9.0 新增的快捷刷卡 hook 在云主机完成构建/静态校验/JVM 单测，**尚未真机验证**（见仓库根目录 `README.md`）。

## v1.1.0 深度优化：HyperOS 运行期身份伪装 + 云同步总开关

- **`HyperOsIdentity`（仅在已勾选的 App 作用域进程内生效）**：
  - 反射修正 `android.os.Build` 的 `MANUFACTURER=Xiaomi`、`BRAND=Redmi`、`MODEL=22041216C`、`DEVICE/PRODUCT=xaga`、`BOARD=mt6895`、`DISPLAY/ID/INCREMENTAL=OS4.0.11.0.XHPCNXM`、`FINGERPRINT=Xiaomi/xaga/xaga:<Android版本>/OS4.0.11.0.XHPCNXM/...:user/release-keys`、`TAGS=release-keys`、`TYPE=user`。
  - hook `android.os.SystemProperties.get/getInt/getBoolean/getLong`：返回 HyperOS 属性（MIUI 版本、HyperOS 版本、区域、mod_device、厂商/机型/build 字段），隐藏 `ro.lineage.*`、`ro.modversion`、`ro.cm.version`、`ro.infinity.version` 等自定义 ROM 属性。
  - 不修改 `Build.VERSION.RELEASE` / `SDK_INT`，避免 App 按 API 级别走错分支。
  - `shim-only` 与 `full-stack` 两类作用域 App 都会应用；系统框架/SystemUI 不应用，NFC 包跳过。
- **开机配置补齐**：`service.sh` 增加 `captive_portal_detection_enabled=1` 与 `sync_auto_setting=1`（相册云同步总开关），日志记录 `sync_auto=`。
- **验证**：`tools/verify-module.py` `[OK]`；`HyperOsCompatProfileTest` 34 项、`HyperOsIdentityMapTest` 32 项、`DoubleTapTrackerTest` 15 项通过；**尚未真机验证**。
- **版本**：模块 `v1.1.0-hyperos-identity`（versionCode 19），LSPosed APK `1.1`（versionCode 10）；`service.sh` 自动升级判断同步为 `1.1`。

## v1.0.0 新增：HyperOS 按应用兼容 profile + 国内网络/时间配置

- **HyperOS 兼容 profile**（`HyperOsCompatProfile`，直接以 LSPosed 作用域作为按应用开关）：
  - 小米服务全栈 7 个包（`com.xiaomi.account`、`com.miui.cloudservice`、`com.miui.tsmclient`、`com.mipay.wallet`、`com.miui.nextpay`、`com.miui.gallery`、`com.miui.newmidrive`）为 `full-stack`：注入完整 `miui-framework` / `micloud-sdk` / NFC 支持库，并执行原有 TSM/账号 hook。
  - 其他被勾选进本模块作用域的普通 App 为 `shim-only`：只把 `miui-compat-fix` 的兼容桩前插到目标 ClassLoader（`miui.os.Build`、`android.provider.MiuiSettings`、`MiuiBuild` 等），不注入小米完整支持库，不执行专有 hook。
  - `android` / `com.android.systemui` 只装快捷刷卡 hook；`com.android.nfc` 明确跳过。
  - 给国产 App 开兼容 profile：在 LSPosed 管理器把该 App 加入本模块作用域并重启。
- **国内网络/时间默认配置**：`service.sh` 开机写入 `captive_portal_http_url` / `captive_portal_https_url` = `connectivitycheck.platform.hicloud.com/generate_204`，fallback 增加 `wifi.vivo.com.cn/generate_204`，并设置 `ntp_server=ntp.aliyun.com`（持久化在 SettingsProvider）。
- **LSPosed 模块版本升到 1.0（versionCode 9）**，模块 `versionCode=18`；`service.sh` 自动安装/升级判断同步为 `1.0`。
- 验证：`tools/verify-module.py` `[OK]`；`tools/test-hyperos-profile.sh` 34 项通过；**尚未真机验证**。

## v0.9.0：快捷刷卡（双击电源键 / 双击 Home 键 / 双击全面屏小白条）

- **LSPosed 作用域新增 `android`（系统框架）与 `com.android.systemui`（系统界面）**，共 9 个作用域。
- `system_server`（`android` 作用域）：
  - `GestureLauncherService.interceptPowerKeyDown()`：监听电源键按下，40~300ms 内两次按下 → 以 `event_source=double_click_power` 启动 `com.miui.tsmclient/.ui.quick.DoubleClickActivity`，并跳过原方法（`outLaunched=true`），不触发系统相机/原生钱包双击。
  - `PhoneWindowManager.performKeyAction(Action.MENU, KEYCODE_HOME, 0)`：三键/两键导航或实体 Home 键双击 → 以 `event_source=com_miui_home` 启动 `DoubleClickActivity`；`service.sh` 把 `key_home_double_tap_action` 设为 `1`（MENU，LineageOS 据此延迟单击以识别双击，hook 会吞掉 MENU 键）。
- `com.android.systemui`：hook `InputEventReceiver.dispatchInputEvent()`，在全面屏手势导航（`navigation_mode=2`）下识别底部小白条区域（`navigation_bar_gesture_height`）内的双击 → 以 `event_source=com_miui_home` 启动 `DoubleClickActivity`（`DoubleTapTracker` 状态机，带输入去重、滑动/超时过滤）。
- `service.sh` 开机持久化设置：`key_home_double_tap_action=1`、关闭系统相机双击电源键（`camera_double_tap_power_gesture_disabled=1`）与原生 wallet 双击（`double_tap_power_button_gesture_enabled=0`），避免抢占；并设置 `global power_button_double_press=3`（无目标 Activity，双击本身不动作），使 PhoneWindowManager 将电源键单击延后 multipress timeout(~300ms)，避免第一次按下就立即灭屏。
- 已知取舍：三键导航下 Home 单击会因识别双击而延迟约 300ms；电源键单击同样会延迟约 300ms 再休眠；全面屏手势下 Android 小白条本身不是可点击控件，双击 hook 位于 InputMonitor 层，不会阻断原触摸流向应用。

## v0.8.1 要点

- **AOSP NFC 保留 + NfcCompat(`io.github.wumisc.minfc`)**：`sharedUserId="android.uid.nfc"`、nfc 证书签名，启动时注册 `mi_nfc` Binder（`IMiNfcAdapter` 事务号对齐），配合 `sepolicy.rule` 持久放行；`com.nxp.nfc.nq` 指向现代 NXP 实现别名。
- **CN MITSMClient 补丁**：knownCerts + `TSMFeatureProvider` 放行原签钱包 + versionCode 4366（nfc 证书重签）。
- **SecureElement OMAPI 补丁**：`system/app/SecureElement/SecureElement.apk` 替换 `AccessControlEnforcer.readSecurityProfile()` 为 `mUseArf=false; mUseAra=false; mFullAccess=true`，用 AOSP platform testkey 重签（与 `android.uid.se` 共享 UID 签名一致），解决重签 CN TSM 被 eSE ARA-M 拒绝导致的“NFC 异常”。
- **钱包 `IdProviderImpl` 修复**：`system/framework/org.apache.http.legacy.jar` 追加 `classes2.dex` 兼容桩（`IdProviderImpl` 等），无需重签钱包。
- **开机授权修复**：`service.sh` 中 `pm install/pm grant` 等输出重定向到 `/dev/null`（不再写 `/data/adb` 日志，避免 `Failure calling service package`）；补 `GET_ACCOUNTS` 等权限；`boot_completed` 后 `sleep 45` 再等待 package service 连续 3 次就绪；每次授权后打印 `grants done: <pkg>`。
- **CN 全栈**：账号、云服务、云盘、相册、钱包（原签）、MINextpay、UPTsmService（银联原签）、LSPosed 兼容模块 `io.github.wumisc.xiaomiport`。

## 模块内布局（二进制仅存在于构建产物，不入 Git）

```
files/XiaomiPortLsposed.apk                          LSPosed 兼容模块 APK（1.1；首次开机自动安装/升级）
files/MuyuMiCloudPerms.apk                           权限声明 APK
system/framework/miui-compat-fix.jar                 兼容桩 dex（与 LSPosed APK 同一份 dex）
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
2. 首次开机等待 `service.sh` 自动安装/升级 LSPosed 兼容模块（1.1）并授权（约 1 分钟）。
3. 打开 LSPosed 管理器 → 启用「小米服务栈兼容模块」→ 勾选 **9 个作用域**：
   `com.xiaomi.account`、`com.miui.cloudservice`、`com.miui.tsmclient`、`com.mipay.wallet`、`com.miui.nextpay`、`com.miui.gallery`、`com.miui.newmidrive`、**`com.android.systemui`**、**`android`（系统框架）**。
   **不要勾选 `com.android.nfc`**。
4. 勾选新增的两个系统作用域后**重启一次**（LSPosed 对 system_server/SystemUI 生效需要重启）。
5. 查看 `/data/adb/redmi-mipay-aosp-v04.log`：确认 `tmpfs overlay ok: /system/app/SecureElement`、`grants done:` 全部出现、`mi_nfc binder registered=1`、`quick swipe settings: home_double_tap=1 camera_disabled=1 wallet_enabled=0`。
6. 快捷刷卡验收：
   - 亮屏/锁屏下快速双击电源键 → 出现小米智能卡刷卡页（日志 `XiaomiPort: Power double tap handled -> quick swipe`）。
   - 三键导航双击 Home 键，或全面屏手势双击底部小白条 → 出现刷卡页（日志 `Home double tap handled` / `SystemUI bottom gesture-bar double tap`）。
7. 确认小米账号已登录，再打开小米钱包 / 智能卡 / 云服务 / 云盘 / 相册。