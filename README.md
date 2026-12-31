# redmi-mipay-aosp

在类原生 Android 17（Project Infinity-X 4.3 / LineageOS 24 基线，KernelSU，xaga / Redmi Note 11T Pro+ 22041216C）上移植**国内版小米智能卡（交通卡/门禁卡）+ 小米钱包 + 小米账号 + 云服务 + 云盘 + 相册云同步**的 KernelSU 模块源码工作区。

> 本仓库**只保存源码、脚本与文档**，不包含任何第三方 APK/JAR/SO 或打包后的模块 zip（完整包见下方“模块包下载”）。

## 当前版本：v1.1.1（SystemUI 启动稳定性修复 + 输入热路径去 Binder 化）

`module/module.prop`：`version=v1.1.1-stability`，`versionCode=20`

### v1.1.1 修复：启动期 SystemUI 崩溃循环与稳定性优化

- **移除冗余 tmpfs overlay**：v1.1.0 及更早版本的 `post-fs-data.sh` 在 KernelSU magic mount 尚未挂载时误判“KSU mount 不可见”，总会把整个 `system_ext` 拷贝到 `/data/local/tmp/.mipay-ovl` 并再对 `/system/framework`、`/system_ext/...` 做一层 overlay；实际启动后 `/proc/mounts` 同时存在 tmpfs overlay 和 KernelSU overlay，`/system/framework` 成为双层嵌套。12-30 启动期全系统应用 `Context.getResources()` 返回 null、`GraphicsEnvironment.queryAngleChoice` NPE、SystemUI 约 47ms 一次连崩 20 次并多次重启，与该结构高度吻合。
  - v1.1.1 的 `post-fs-data.sh` 只做属性伪装、残留清理、SELinux label 与模块源文件校验，不再自建任何 overlay；挂载完全交给 KernelSU magic mount（该设备实测 KSU overlay 可正常覆盖全部模块目录）。
  - `service.sh` 在启动完成后校验 `/system`、`/system_ext` 覆盖文件清单、检查 `/proc/mounts` 是否仍有旧版 `mipay-ovl`、并输出 `lspctl status` 诊断；去掉固定 `sleep 45`，启动完成后直接进入 `wait_pm` 轮询。
- **SystemUI 小白条双击输入热路径去 Binder 化**：`BottomDoubleTapObserver` 原先在每次 `ACTION_DOWN` 都在 SystemUI 主线程同步调用 `Settings.Secure.getInt(navigation_mode)` 与 `WindowManager.getMaximumWindowMetrics()`；现在改为 `Application.onCreate` 后由独立 `HandlerThread` 异步初始化，导航模式用 `ContentObserver` 更新、屏幕尺寸/手势条高度用 `ComponentCallbacks` 异步刷新，`dispatchInputEvent` 热路径只读 volatile 缓存；初始化前直接忽略触摸。同时仅挂 SystemUI / system_server 主进程，避免多进程重复 hook。
- **LSPosed 模块 APK** 升级到 `versionCode=11 / versionName=1.2`，`service.sh` 自动更新判断改为 `1.2`；构建脚本固定使用 `keys/xiaomiport-debug.keystore`，避免每次构建清空 `build/` 后重新生成密钥导致 `INSTALL_FAILED_UPDATE_INCOMPATIBLE`；设备上旧版 0.7 签名不一致时，`service.sh` 会自动卸载旧模块 App 后全新安装 1.2。
- **验证状态**：`sh -n`、JVM 单测 15+34+32 项、`tools/verify-module.py` `[OK]`、APK 签名校验通过；**因当前执行策略禁止整机重启，尚未在 xaga 重启后复验**。设备实测（重启前）确认当前 LSPosed `System server: not connected`、模块作用域为 0，Xposed hook 实际未激活。

### v1.1.0（HyperOS per-app 运行期身份伪装）

### v1.1.0 深度优化：HyperOS 运行期身份伪装 + 云同步总开关

- **`HyperOsIdentity`（只在已勾选的 App 作用域进程内生效）**：
  - 反射修正 `android.os.Build`：`MANUFACTURER=Xiaomi`、`BRAND=Redmi`、`MODEL=22041216C`、`DEVICE/PRODUCT=xaga`、`BOARD=mt6895`、`DISPLAY/ID/INCREMENTAL=OS4.0.11.0.XHPCNXM`、`FINGERPRINT=Xiaomi/xaga/xaga:<Android版本>/OS4.0.11.0.XHPCNXM/...:user/release-keys`、`TAGS=release-keys`、`TYPE=user`。
  - hook `SystemProperties.get/getInt/getBoolean/getLong`：返回 HyperOS 属性（MIUI/HyperOS 版本、区域、mod_device、厂商/机型/build 字段），隐藏 `ro.lineage.*`、`ro.modversion`、`ro.cm.version`、`ro.infinity.version` 等自定义 ROM 属性。
  - 不修改 `Build.VERSION.RELEASE` / `SDK_INT`，避免 App 按 Android API 级别走错分支。
  - `shim-only` 与 `full-stack` 作用域 App 都应用；系统框架/SystemUI 不应用，`com.android.nfc` 跳过。
- **开机配置补齐**：`service.sh` 增加 `captive_portal_detection_enabled=1` 与 `sync_auto_setting=1`（相册云同步总开关）。
- **验证状态**：`tools/verify-module.py` `[OK]`；JVM 单测 34 + 32 + 15 项通过；**尚未真机验证**。

### v1.0.0：HyperOS 兼容 profile + 国内网络/时间默认配置

- **HyperOS 按应用兼容 profile（直接复用 LSPosed 作用域作为开关）**：
  - 小米服务全栈 7 个包（`com.xiaomi.account`、`com.miui.cloudservice`、`com.miui.tsmclient`、`com.mipay.wallet`、`com.miui.nextpay`、`com.miui.gallery`、`com.miui.newmidrive`）继续注入 `miui-framework` / `micloud-sdk` / NFC 支持库并执行原有 TSM/账号 hook。
  - 其他被加入本模块 LSPosed 作用域的 App 自动进入 `shim-only` profile：只把 `miui-compat-fix` 的兼容桩前插到目标 ClassLoader（`miui.os.Build`、`android.provider.MiuiSettings`、`com.xiaomi.account.utils.MiuiBuild` 等），不注入小米完整支持库，也不执行智能卡/账号 hook；解决“全局 HyperOS 属性可见但 App 缺 MIUI 类”导致的兼容问题。
  - `android` / `com.android.systemui` 只执行快捷刷卡系统 hook；`com.android.nfc` 明确跳过。
  - **给某个国产 App 开 HyperOS 兼容 profile**：在 LSPosed 管理器把该 App 也加入本模块作用域并重启即可（只对显式勾选的作用域生效，不向未勾选 App 全局注入）。
- **国内网络/时间默认配置**：`service.sh` 开机持久化写入 `captive_portal_http_url` / `captive_portal_https_url` 为 `connectivitycheck.platform.hicloud.com/generate_204`，fallback 增加 `wifi.vivo.com.cn/generate_204`，并设置 `ntp_server=ntp.aliyun.com`，减少类原生 Wi-Fi 误报“网络受限”和 NTP 同步慢。
- **验证状态**：`tools/verify-module.py` 输出 `[OK]`；JVM 单测 `DoubleTapTrackerTest` 15 项 + `HyperOsCompatProfileTest` 34 项通过；**尚未真机验证**。

### v0.9.0 新增：快捷刷卡（双击电源键 / 双击 Home 键 / 双击小白条）

### v0.9.0 新增：快捷刷卡（双击电源键 / 双击 Home 键 / 双击小白条）

- **LSPosed 作用域新增 `android`（系统框架）与 `com.android.systemui`（系统界面）**，共 9 个作用域；更新模块后需在 LSPosed 管理器勾选这两个新作用域并重启一次。
- **双击电源键**（`system_server`）：hook `GestureLauncherService.interceptPowerKeyDown()`，40~300ms 内两次电源键按下 → 携带 `event_source=double_click_power` 启动 `com.miui.tsmclient/.ui.quick.DoubleClickActivity`；跳过原方法并置 `outLaunched=true`，不与系统相机/原生钱包快捷键冲突。
- **双击 Home 键**（`system_server`）：`service.sh` 把 LineageOS `key_home_double_tap_action` 设为 `1`（MENU）；hook `PhoneWindowManager.performKeyAction(Action.MENU, KEYCODE_HOME, 0)` 拦截三键/两键导航与实体 Home 键双击，改为 `event_source=com_miui_home` 启动 `DoubleClickActivity`。
- **双击全面屏小白条**（`com.android.systemui`）：hook `InputEventReceiver.dispatchInputEvent()`，在手势导航（`navigation_mode=2`）下识别底部 `navigation_bar_gesture_height` 区域内的双击（`DoubleTapTracker` 状态机：去重、超时/滑动过滤），以 `event_source=com_miui_home` 启动 `DoubleClickActivity`。
- **持久化设置**：`service.sh` 每次开机写入 `key_home_double_tap_action=1`、`camera_double_tap_power_gesture_disabled=1`、`double_tap_power_button_gesture_enabled=0`、`global power_button_double_press=3`（让电源键单击延后 ~300ms 再休眠，否则第一下就灭屏），并记录到 `/data/adb/redmi-mipay-aosp-v04.log`。
- **验证状态**：云主机完成全量构建、`tools/verify-module.py` 静态检查（`[OK]`）与 `tools/test-quick-swipe.sh` JVM 单测（15 项通过）；**尚未真机验证**按键/触摸实际效果。三键导航下 Home 单击与电源键单击会因等待双击而延迟约 300ms。

### v0.8.1 已做的主要修复（均已真机验证）

- **AOSP NFC + NfcCompat(`io.github.wumisc.minfc`)**：保留 AOSP NFC，自编 `NfcCompat.apk` 以 `android.uid.nfc` 注册 `mi_nfc` Binder，并补 `sepolicy.rule` 永久放行；`com.nxp.nfc.nq` 指向现代 NXP 库别名。
- **CN MITSMClient 补丁**：`tools/patch-tsm-athens.py` 给签名权限加 `knownCerts`、放行原签钱包、versionCode +1；CTA 代理返回 `RESULT_FIRST_USER`。
- **真实账号登录可见**：`module/service.sh` 开机自动 `reinstalled --force-queryable` + `pm grant`（含 `GET_ACCOUNTS`、`READ_CONTACTS`、`READ_PHONE_STATE`、定位等），并在日志输出 `grants done: <pkg>`；修复了 root 脚本把 `pm` 输出重定向到 `/data/adb` 下日志导致 `Failure calling service package` 的坑。
- **交通卡 NFC 异常修复**：`tools/patch-secure-element.py` 反编译并替换 `/system/app/SecureElement/SecureElement.apk` 的 `AccessControlEnforcer.readSecurityProfile()`，令 OMAPI 走 `mFullAccess=true`，绕过 eSE ARA-M 对重签 CN APK 的拒绝；用 AOSP platform testkey 重签以保持 `android.uid.se` 共享 UID 兼容。真机已验证 TSM 读取 eSE CPLC/APDU 正常并能加载真实交通卡产品（如盛京通）。
- **小米钱包 `IdProviderImpl` 缺失修复**：`tools/prepare-los-v06.py` 的 `merge_http_legacy_jar()` 把兼容桩 dex 合并进 `org.apache.http.legacy.jar`（`classes2.dex`），无需重签钱包。
- **中文版全栈**：CN 小米账号、云服务、云盘、相册、钱包（原签）、MINextpay、UPTsmService（银联原签）。
- **相册云同步开关**：真机确认 `SyncUtil.isGalleryCloudSyncable()` 需要 `sync_auto_setting=1` 且 `ContentResolver.getSyncAutomatically(account, "com.miui.gallery.cloud.provider")` 为真；`settings put secure sync_auto_setting 1` 可打开总开关（相册同步仍需账号在线态有效）。

### 真机验证结论（v0.8.1 重启后）

- `post-fs-data.sh`：`/system/app/SecureElement/SecureElement.apk`（127398 bytes）overlay 成功，`/system/framework/org.apache.http.legacy.jar`（494819 bytes）生效。
- `service.sh`：7 个包授权完成（`grants done: ...`），`mi_nfc binder registered=1`。
- 智能卡：进入 `CardListActivity`，eSE APDU 正常，无 crash。
- 钱包：`MiFinanceActivity` 正常前台，无 crash，日志不再出现 `IdentifierManager: ClassNotFoundException`。
- 云服务 / 云盘：账号已登录，云容量与云盘列表接口正常。
- 相册：本地照片正常展示；打开同步总开关后系统弹出“云同步/立即同步”页面。若要完成相册真实云端上传/下载，可能需要在系统里重新验证一次小米账号（QuickLogin/安全验证，需要用户本人输入密码或验证码）。

### 待办 / 未完成

下一阶段计划见 [`NEXT_STAGE_PLAN.md`](NEXT_STAGE_PLAN.md)，顺序为：

1. **M1 智能卡收尾验收（真机）**：完成交通卡真实充值/闸机刷卡、门禁模拟与重启/灭屏/NFC 切换稳定性矩阵。
2. **M2 云服务/云盘/相册同步闭环（真机 + 用户安全验证）**：云盘上传/下载/删除，相册真实上传/下载，补只读诊断脚本。
3. **M3 设备互联 `xiaomi-device-hub` v0.2（云端可做）**：真机 UI 验收、离线重连、场景、Token 加密、局域网发现、测试与外部调试包。
4. **M4 MiPush 米家通知桥（ROM 侧，M3 稳定后）**：按 Athens Apache-2.0 作业移植 `MiPushNotificationBridge` 与 NMS 补丁。
5. 暂缓：小米健康、手环/手表、妙享投屏、小米耳机 MMA SDK、Mi Pay 完整支付、自由窗口/分屏（已有独立 `native-window` 工程）。

## 模块包下载（不上传 GitHub）

- **v1.1.1 完整包（约 306 MB，320,846,426 bytes，SHA-256 `3653f554933ad046e0ee39eec9f371108c63c9c78c62f13925f3ead617e50b33`）**：
  https://aka.doubaocdn.com/s/Z9ffVh533W
  - 修复启动期与 KernelSU 双层 overlay 导致的 SystemUI/系统应用 Resources NPE 崩溃循环；去掉固定 45 秒启动等待；SystemUI 小白条双击输入热路径异步缓存；LSPosed 模块 1.2。刷入后重启，等待 `service.sh` 完成（日志新增 `module overlay files`、`no legacy tmpfs overlay`、`lsposed status`）。
- **v1.1.0 完整包（约 306 MB，320,844,133 bytes，SHA-256 `72487e9fc3bf01db1cd3f98ef52290bc60a78c46963cf83ced4ef8de49abc97e`）**：
  https://aka.doubaocdn.com/s/2qAIPtUylm
  - 新增 HyperOS per-app 运行期身份伪装（Build 字段 + SystemProperties + 隐藏 LineageOS 属性）与 `sync_auto_setting=1`；**尚未真机验证**。刷入后等待 `service.sh` 自动升级 LSPosed 模块到 1.1，再在 LSPosed 中勾选全栈 9 个作用域并重启。
- v1.0.0 回退包（约 306 MB，320,838,362 bytes，SHA-256 `8239cc0e37265c5bf517f08cda68bd7362965e936b3145943880f4b604b1628c`）：
  https://aka.doubaocdn.com/s/e0orSxepF6
  - HyperOS 按应用兼容 profile（普通作用域 App 仅注入 MIUI 兼容桩）与国内 captive portal / NTP 默认配置；尚未真机验证。
- v0.9.0 回退包（约 306 MB，320,835,885 bytes，SHA-256 `611f26f9bb8be478024d310c4dbc499657fbc37279c65d49518942c9f0416b80`）：
  https://aka.doubaocdn.com/s/MBYq2uHjwN
  - 双击电源键 / Home 键 / 小白条快捷刷卡；尚未真机验证。
- v0.8.1 稳定回退包（约 306 MB，SHA-256 `b44089a3a598eb7a2ca250be0f7884e44c980343f4980cb0cd92963080ae0067`，已真机验证）：
  https://aka.doubaocdn.com/s/LHU29JmArj
- 中国移动云盘 `GitHub项目/redmi-mipay-aosp/` 同步待下次登录后补齐。

## 仓库结构

| 路径 | 说明 |
|---|---|
| `README.md` | 本文件，当前状态与使用说明 |
| `NEXT_STAGE_PLAN.md` | 下一阶段计划（M1 智能卡收尾、M2 云/相册闭环、M3 设备互联、M4 MiPush） |
| `LOCALIZATION_PAIN_POINTS.md` | 类原中国行本土化痛点调研与逐项适配优先级（39 条参考资料） |
| `PHASE8_V06_ATHENS_AOSP_NFC.md` | v0.6 阶段说明与风险（历史） |
| `PHASE7_V05_CN_FULLSTACK.md`、`PHASE6_V04_FULLSTACK.md`、`PHASE5_LOS_FLASH_TEST.md`、`PHASE4_LOS_REPORT.md`、`PHASE3_REPORT.md`、`PHASE1_REPORT.md` | 各阶段报告（历史） |
| `PLAN.md`、`RESEARCH.md`、`ANALYSIS.md`、`THIRD_PARTY_NOTICES.md`、`V04_STATIC_CHECK.md` | 计划、调研、静态分析、署名与检查记录 |
| `module/` | 模块源码：`module.prop`、`post-fs-data.sh`、`service.sh`、`customize.sh`、`system.prop`、`sepolicy.rule`、`README.md` 以及权限/同步/selinux 配置（APK/JAR 等二进制不入库） |
| `compat/nfc-compat/` | NfcCompat 源码（`io.github.wumisc.minfc`，注册 `mi_nfc`） |
| `compat/cta-proxy/` | CTA 声明代理源码 |
| `lsposed-src/` | LSPosed 兼容模块 `io.github.wumisc.xiaomiport` 源码与兼容桩；`HyperOsCompatProfile` 按应用选择 full-stack / shim-only |
| `tools/prepare-los-v06.py` | 幂等构建脚本：AOSP NFC + NfcCompat + TSM 补丁 + SecureElement 补丁 + http-legacy 合并 + CN 全栈资产装配 |
| `tools/patch-tsm-athens.py` | 国行 MITSMClient 26.12 补丁（knownCerts / TSMFeatureProvider / versionCode） |
| `tools/patch-secure-element.py` | SecureElement `AccessControlEnforcer` smali 补丁（OMAPI fullaccess） |
| `tools/patch-account-aosp.py` | 账号 APK 兼容补丁 |
| `tools/verify-module.py` | 模块静态自检（v0.9.0 / versionCode 17，含快捷刷卡 dex 标记） |
| `tools/test-quick-swipe.sh` | 快捷刷卡双击状态机 JVM 单元测试（15 项，无需设备） |
| `tools/test-hyperos-profile.sh` | HyperOS 按应用兼容 profile 判定 JVM 单测（34 项，无需设备） |
| `tools/test-hyperos-identity.sh` | HyperOS 运行期身份映射 JVM 单测（32 项，无需设备） |
| `tools/build-module.sh` | 打包 `module/` 为 `dist/redmi-mipay-aosp-poc-<version>.zip` |
| `tools/collect-*.sh`、`tools/extract-stock-pay.sh`、`tools/fetch_payload_range.py`、`tools/analyze-components.py` | 取包/采集/分析脚本 |
| `tools/prepare-los-v05.py`、`v04`、`v03`、`stage-module-v2.py` | 历史版本构建脚本 |

## 构建（需要自备第三方资产）

构建脚本依赖未被提交到本仓库的第三方二进制资产（国行 HyperOS APK、AOSP `SecureElement.apk` / `org.apache.http.legacy.jar`、smali 工具 jar、AOSP platform testkey 等），请按脚本内路径放入对应目录后运行：

```bash
python3 tools/prepare-los-v06.py
python3 tools/verify-module.py     # 应输出 [OK]
bash tools/test-quick-swipe.sh     # 快捷刷卡双击状态机单测（可选）
bash tools/test-hyperos-profile.sh # HyperOS 兼容 profile 判定单测（可选）
bash tools/test-hyperos-identity.sh # HyperOS 身份映射单测（可选）
bash tools/build-module.sh
```

真机刷入：KernelSU 管理器刷 zip → 重启 → 等待 `service.sh` 完成 → 首次使用先确认小米账号已登录，再打开钱包/智能卡/相册/云盘。日志：`/data/adb/redmi-mipay-aosp-v04.log`。

## 致谢与许可

- 参考并致敬 [YuanHuakk/athens_manifest](https://github.com/YuanHuakk/athens_manifest) 的 AOSP NFC / NfcCompat / CTA / 补丁思路（Apache-2.0，见 `THIRD_PARTY_NOTICES.md` 与 `LICENSES/Apache-2.0.txt`）。
- 本项目源码以仓库内 LICENSE / 各文件声明为准；第三方 APK 版权归原厂商所有，不在本仓库分发。