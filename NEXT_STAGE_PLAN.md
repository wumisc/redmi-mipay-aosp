# 下一阶段计划（v0.9 收尾验收 + 设备互联 v0.2）

> 制定时间：2026-12-27
> 目标设备：xaga / Redmi Note 11T Pro+（22041216C），Project Infinity-X 4.3（Android 17 / LineageOS 24 基线），KernelSU + LSPosed。
> 关联工程：本仓库（智能卡 / 钱包 / 账号 / 云服务 / 云盘 / 相册）与 `wumisc/xiaomi-device-hub`（设备互联独立 App）。
> 小窗不在本计划内：已由独立的 `native-window` 工程承接，不混入本模块。

## 1. 当前基线（已确认）

| 模块 | 已有进展 | 尚未闭环 |
| --- | --- | --- |
| 智能卡（交通卡/门禁卡） | v0.8.1 真机可进 `CardListActivity`，eSE CPLC/APDU 正常，无 crash；能加载真实交通卡产品（如盛京通）；AOSP NFC + `NfcCompat(mi_nfc)` + CN TSM 补丁链路已打通；v0.9.0 已构建快捷刷卡 hook（双击电源/Home/小白条，静态校验+15 项 JVM 单测通过） | 真实开卡/充值/闸机刷卡未验证；重启/灭屏/切 NFC 等稳定性矩阵未系统跑；门禁模拟未验证；v0.9.0 快捷刷卡需勾选 LSPosed 新作用域（`android` + `com.android.systemui`）并真机验收双击效果 |
| 小米账号 / 钱包 | 账号可见且已登录；钱包 `MiFinanceActivity` 正常前台，无 `IdentifierManager` 崩溃 | 开卡、余额支付等需本人账号操作；不建议碰银行卡/Mi Pay 完整支付 |
| 云服务 / 云盘 | 账号在线；云容量、云盘列表接口正常 | 云盘上传/下载/删除/大文件/后台保活未实测 |
| 相册 | 国内版经典 Java 架构相册可本地展示；同步总开关和系统“云同步/立即同步”页面已出现 | 真实相册上传/下载未验证，卡在小米账号安全验证（QuickLogin/验证码，需用户本人完成） |
| 设备互联 `xiaomi-device-hub` | v0.1.0 源码已推送；4×2 小部件、Compose 二级面板、QS 磁贴、系统设备控制面板、局域网 miIO、演示模式、真实 IP+Token 管理、67 项单测/集成测试、Lint 0 error | 真机小部件/磁贴/控制面板/真实小米设备 miIO 未验证；场景、离线重连、Token 加密、设备发现等仍是路线项 |

**总体判断**：私有协议（妙享、健康、手环/手表、米家推送、耳机 MMA SDK）没有公开源码，本阶段不再追这些；先把已打通的智能卡、云盘、相册云同步做真实验收闭环，同时用独立 App 持续迭代设备互联——这是目前唯一可以不等真机、不等闭源资料、持续稳定出成果的方向。

## 2. 总原则

1. **先固化，再扩展**：`v0.8.1` 作为当前稳定基线；未经真机验证的改动不直接覆盖旧包。
2. **分两条时间线**：
   - **真机窗口**（用户连接手机时，一次性做完）：智能卡真实刷卡验收、相册云同步账号验证、真机日志采集。
   - **云端可做**（平时离线）：`xiaomi-device-hub` v0.2 迭代、单元/回环/soak 测试、ROM 补丁静态准备、文档与构建脚本。
3. **只做有把握、可回退的改动**：KernelSU 模块只挂载不写系统；刷入前可卸载；eSE 不做清空/格式化。
4. **仓库只放源码与文档**：GitHub 不发布 APK/模块 zip；构建产物走外部链接，并按既有约定同步到中国移动云盘 `GitHub项目/<项目名>/`。
5. **不复制受限代码**：`XiaoMi/ha_xiaomi_home` 仅作协议研究，不拷代码；Athens（Apache-2.0）可学习移植，保留声明；原厂私有 APK/SO 不入库。

---

## 3. 里程碑与验收门槛

### M1 · 智能卡收尾验收（真机窗口，优先）

**目标**：把“能打开”推进到“真实可用且稳定”。

**执行项**

1. 刷入/确认 `v0.8.1` 模块，按 `module/README.md` 检查：
   - `/data/adb/redmi-mipay-aosp-v04.log` 中 `mi_nfc binder registered=1`、`grants done:` 正常；
   - `pm path com.miui.tsmclient`、`pm path io.github.wumisc.minfc`、`pm path com.android.nfc` 正常。
2. 智能卡真实链路（用户本人操作，小额/新卡优先）：
   - 打开智能卡 → 确认已加载的交通卡产品 → 小额充值 → 闸机/公交实际刷一次；
   - 测试一张门禁卡模拟（如条件允许，先只读测试，不覆盖唯一实体卡）。
3. 稳定性矩阵：
   - 连续重启 3 次后进入智能卡并读卡；
   - 灭屏 30～60 分钟后直接刷一次；
   - 切换 NFC 开关、飞行模式、Wi-Fi/5G 切换；
   - 记录 logcat（`tools/collect-los-nfc-logs.sh`）与 `dmesg | grep avc`。
4. 若出现失败，按“APK 扫描/签名 → 类缺失 → 权限/SELinux → eSE/OMAPI → TSM 服务端”顺序排查，不随意改 eSE 或重签钱包。

**验收门槛**

- 至少一张交通卡完成「读取 → 小额充值 → 实际闸机刷卡」；
- 3 次重启 + 灭屏后无崩溃、无 NFC 异常、无需手动重启服务；
- 输出 `PHASE9_SMART_CARD_ACCEPTANCE.md`，记录日志与结论。

**明确不做**：不追 Mi Pay 银行卡支付、不碰银联完整支付、不做 eSE 清空/格式化、不为了过风控改设备指纹到其他机型。

---

### M2 · 云服务 / 云盘 / 相册云同步闭环（真机 + 用户安全验证）

**目标**：确认云盘不是“只能看列表”，相册不是“只弹窗不上传”。

**执行项**

1. 云服务 / 云盘：
   - 上传 1 个小文件、1 个较大文件（如 50～100 MB），在网页端/另一设备确认可见；
   - 下载回本机、删除、重命名，重启后状态保持；
   - 后台切到桌面/锁屏 10 分钟后再检查同步状态与通知。
2. 相册云同步：
   - 用户本人在系统里重新完成一次小米账号安全验证（QuickLogin/验证码），不要在模块里绕过风控；
   - 确认 `settings get secure sync_auto_setting` 为 `1`，账号状态在线；
   - 拍一张新照片，等待同步完成后在小米云网页端确认出现；
   - 从云端下载一张照片到本机，确认可打开；
   - 删除照片验证云同步删除行为，重启后再验一次。
3. 增加一个只读诊断脚本 `tools/collect-sync-diag.sh`（不改 APK）：
   - 输出账号类型/在线状态、`sync_auto_setting`、`ContentResolver.getSyncAutomatically` 相关 dumpsys、云服务/相册/云盘进程与最近 sync 记录、过滤后的 logcat，方便下次真机一次定位。

**验收门槛**

- 云盘完成「上传 → 他端可见 → 下载 → 删除」闭环；
- 相册至少一张新照片上传成功并能在云端看到，一张云端照片可下载查看；
- 重启后同步开关仍生效，无反复崩溃/ANR；
- 输出 `PHASE10_CLOUD_GALLERY_ACCEPTANCE.md`。

**止损规则**：如果账号安全验证无法完成或服务端持续风控拒绝，就停在“本地相册可用 + 云服务/云盘列表正常”，把具体弹窗/日志写入文档，不再尝试绕过验证；不把云同步当成必然承诺。

---

### M3 · 设备互联 `xiaomi-device-hub` v0.2（云端可做，当前主力开发线）

**目标**：不等小米私有协议，用公开 API/局域网 miIO 把独立 App 做成可用、可测、可演示的稳定版本。

**第一优先级（v0.2）**

1. **真机 UI 验收清单落地**：根据 `docs/testing.md` 验证 4×2 小部件尺寸/点击热区、二级面板、QS 磁贴、系统设备控制面板；把结果与修复写回仓库。
2. **稳定性与状态**：
   - 设备离线检测与自动重连；
   - 指令失败回滚、超时、重复点击防抖；
   - 多设备/场景（回家、离家、影院）串行/并发与失败汇总；
   - Token 改用 `EncryptedSharedPreferences`（Android Keystore）替代明文。
3. **局域网发现与配置**：
   - miIO 广播发现（只能拿 deviceId/stamp，token 仍需手动/后续云端）；
   - 手动 IP+Token 管理的引导与连通性测试；
   - 按型号的 miIO 方法映射（电视/音箱优先，未知型号回退通用表）。
4. **测试与交付**：
   - 保留现有 67 项测试，新增场景/重连/Token/部分失败路径测试；
   - 跑 `assembleDebug`、`testDebugUnitTest`、`lintDebug`；
   - 外部调试包链接 + SHA-256 写 README，同步中国移动云盘；GitHub 仍只放源码。

**第三优先级（v0.3 可选）**

- `NotificationListenerService` 通知监听兜底：用户授权后聚合米家通知到设备卡片/小部件，不依赖 MiPush 通道；
- 2×2 紧凑小部件/多形态入口。

**验收门槛**

- 真机：点击 4×2 小部件直达二级面板、QS 磁贴可切换、系统控制面板可添加、重启后设备配置保留；
- 无真实小米电视/音箱时，用回环 UDP 假设备 + 演示模式完成状态/失败/soak 测试，并在文档中明确“真实 miIO 方法待真机”；
- 全部单测 + Lint 通过，无 crash。

---

### M4 · 设备互联进阶：MiPush 米家通知桥（ROM 侧，M3 稳定后再做）

**目标**：利用 Athens 公开作业，让米家通知在类原生上不被系统拦截。

**依据**：Athens（Apache-2.0）已有 `MiPushNotificationBridge.java`、NMS `0005`/`0067` 补丁、`config_enableMiPushNotificationForwarding=true` 覆盖、`athens-mipush.xml`（`com.xiaomi.xmsf` 省电/冻结白名单）。

**执行项**

1. 对照 xaga 的 Infinity-X 4.3 `frameworks/base` 源码移植 `MiPushNotificationBridge` 与 NMS 改动，先编译验证，再真机小范围测试；
2. 模块化发布（独立 KernelSU 模块或并入本模块前先评估冲突），保留一键卸载；
3. 真机安装国内版米家，杀掉米家进程后触发设备告警，确认系统通知栏收到通知；
4. 若 ROM 源码/编译环境不足，先产出可审阅补丁 + 静态检查，不盲刷未验证的 framework 改动。

**验收门槛**

- 米家进程被冻结/杀掉后仍能收到 MiPush 设备通知；
- 连续重启、通知分组/取消无异常；
- 卸载模块恢复正常 AOSP 通知行为。

---

## 4. 推荐执行顺序

1. **用户下次连手机时先做 M1 + M2**（约 1 小时内可完成大部分）：智能卡真实刷卡、相册账号验证与云同步测试，一次性采集日志。
2. **平时云端主攻 M3**：`xiaomi-device-hub` v0.2，功能、测试、文档、构建产物外部发布。
3. **M3 出稳定包后再评估 M4**（MiPush 桥）；不提前开新战线。
4. 其余闭源方向（健康、手环/手表、妙享投屏、小米耳机 MMA SDK）暂缓，除非后续出现新的公开源码/可用开源实现。

## 5. 需要用户配合的点

- 真机连接时确认小米账号保持登录；
- 相册云同步需要用户本人完成一次安全验证（验证码/密码），无法代填；
- 智能卡测试准备一张可小额充值的交通卡，优先新卡/小额卡，避免拿唯一余额卡直接试；
- 如要测门禁模拟，确认有可回退的实体卡/门禁环境。

## 6. 本阶段明确暂缓

- 小米健康、手环/手表数据同步；
- 妙享/投屏/跨端互联私有协议逆向；
- 小米耳机 MMA 私有 SDK 与原厂二进制再分发；
- 小米钱包银行卡/Mi Pay 完整支付；
- 米家自由窗口/分屏（已有 `native-window` 独立工程，不在本仓库范围）；
- 从 `XiaoMi/ha_xiaomi_home` 复制代码（许可证禁止用于 App 开发）。

---

## 7. 长期路线：一体化「小米服务底座 + 自研系统 UX」（2026-12-27 追加）

**定位**：目标不是再堆一个兼容模块，而是逐步形成一套「LineageOS/Android 17 内核与框架 + 小米核心服务 + 自研 Launcher / Recents / 小窗 / 控制中心」的一体化系统体验。不 fork 整棵 Android；先以独立工程做垂直切片，稳定后再考虑平台签名系统包或 ROM 集成。

### 7.1 三层边界（不把所有东西塞进同一个包）

| 层 | 工程 | 职责 | 交付形态 |
| --- | --- | --- | --- |
| L1 服务兼容层 | `redmi-mipay-aosp` | 小米账号、云服务、云盘、相册、钱包、智能卡（交通卡/门禁卡）；快捷刷卡 hook；后续日历/相机兼容适配 | KernelSU 模块 + LSPosed 作用域（现有 v0.9.0） |
| L2 应用能力层 | `xiaomi-device-hub` + 独立功能包 | 设备互联 4×2 小部件、QS 磁贴、二级控制面板；相册/日历/相机/卡包入口 | 独立 APK / 后续统一「小米中心」入口 |
| L3 系统 UX 层 | 新工程建议名 `xiaomi-aosp-ux` | Launcher、最近任务（Recents）、自由小窗手势、控制中心/系统界面改造 | 先原型模块/独立系统 App，成熟后平台签名系统包或 ROM 内置 |

**硬约束**：`redmi-mipay-aosp` 仍只放 L1 源码；UX 工程单独建仓，不把小窗/启动器代码混入卡包模块；`native-window` 继续保持独立，可被 UX 层作为小窗引擎对接；GitHub 仍只推源码，APK/模块包走外部链接并同步中国移动云盘。

### 7.2 基础设施与应用补齐顺序

1. **相册**：沿用已可本地展示的 CN 相册；等用户本人完成小米账号安全验证后闭环云同步（M2）。
2. **日历（优先）**：分析 CN 小米日历 APK 与 AOSP `CalendarProvider` / 小米账号同步适配器的依赖；能复用账号与云服务就按 Gallery 同模式加权限与 priv-app；不能同步时退化为「本地日历 + CalDAV/ICS 导入」并记录明确边界。
3. **相机（谨慎后置）**：MiuiCamera 依赖设备私有相机 HAL / MIUI 相机服务，xaga 类原生不一定兼容；先评估 Athens/设备树是否已有可用相机方案，优先 Lineage 相机/Aperture + 相册整合，不盲目移植导致主摄不可用。
4. **设备互联**：继续 M3，4×2 小部件与 QS 磁贴作为 UX 层统一入口的基础组件。
5. **卡包/智能卡**：v0.9.0 快捷刷卡作为系统手势第一块拼图；后续在控制中心/锁屏做统一入口。

### 7.3 L3 自研 UX 的垂直切片

**U0（云端可做）· 源码与可行性设计**
- 拉 LineageOS 24 `Launcher3Quickstep` 相关源码（`RecentsView`、`TaskView`/`TaskViewTouchHelper`、`ActivityManagerWrapper`、`WMShell` 自由窗口/transition 相关类），写清「上滑小窗」改造点与权限/签名要求。
- 评估 `enable_freeform_support`、`force_resizable_activities`、`ActivityOptions.setLaunchWindowingMode(FREEFORM)` 在 Android 17 / LineageOS 24 / Infinity-X 上的可用性；确认平台签名 Quickstep 是否能直接调用隐藏 API，还是需要 ROM 侧补丁。

**U1 · 最近任务「上滑变自由小窗」**
- 先做独立原型（LSPosed 原型模块或 Launcher3 fork 二选一，以源码验证结果决定），实现从 Recents 卡片上滑进入自由窗口并设置初始 bounds；保留下滑/菜单关闭任务，不与「上滑清理」冲突。
- 复用/对接 `native-window` 的小窗能力；写清哪些在 Launcher 进程、哪些在 WMShell/SystemUI 进程。
- 验收：真机上从任意 App 进最近任务 → 上滑卡片变可拖动/缩放小窗；返回全屏、关闭、旋转、分屏切换不崩。

**U2 · Launcher / Recents 视觉与交互重做**
- 自研桌面图标/文件夹/卡片风格、最近任务卡片布局、应用建议；接入 `xiaomi-device-hub` 4×2 小部件与智能卡快捷入口。
- 保持可回退：原型阶段以独立 Launcher 或 LSPosed 模块承载，不改系统分区可卸载。

**U3 · 系统界面融合**
- 控制中心/Quick Settings 加小米设备互联与卡包入口；统一「小米中心」设置页（账号/云/设备/卡包/日历/相册同步状态）。
- 评估 SystemUI/锁屏/手势冲突（v0.9.0 已占双击电源/Home/小白条，需给 UX 手势留统一配置入口）。

**U4 · ROM 级集成（远期）**
- 待 U1-U3 真机稳定后，再决定是否维护 LineageOS 24 派生分支/平台签名系统包；届时再把 Launcher/Recents/SystemUI 改动进 ROM，而不是长期依赖 LSPosed 挂系统 UI。

**当前建议**：U0 与 M3 并行；真机窗口优先做 M1/M2，再用 U1 验证小窗手势。不要在真机未验证前直接大改 SystemUI 或 fork 整包 ROM。

---

## 8. AOSP 基础体验增强层（电话拦截 / 短信拦截 / 原生 App 增强，2026-12-27 追加）

**定位**：类原生缺的不是 APK，而是「系统级规则 + 原生应用体验」。新增独立工程（建议名 `xiaomi-aosp-enhance`，与 `redmi-mipay-aosp` 服务底座、`xiaomi-aosp-ux` 启动器/小窗分开）：
- 用标准系统能力做稳定的拦截核心；
- 用 LSPosed hook 做快速原型和 UI 注入；
- 稳定功能最终下沉到 AOSP 原生 Dialer / Messaging / Contacts / Calendar 的 fork 或 ROM 内置实现。

**原则**：不直接拿小米电话/短信 APK 替换 AOSP（依赖 MIUI 电话框架、权限与私有数据表，移植成本高且升级易碎）；增强 AOSP 原生 App，保留 AOSP 的权限模型与可审计性。电话/短信规则和内容只存本机，不上传、不做云同步；所有拦截可恢复/可查看记录。

### 8.1 电话拦截（优先走标准 API）

- 独立 privileged App 实现 `CallScreeningService`（电话筛查角色 `ROLE_CALL_SCREENING`），模块 `service.sh` 或 ROM overlay 负责授予角色/权限；
- 规则：黑名单、白名单、联系人/VIP 例外、前缀/正则、拒接未知号码、SIM 卡维度、免打扰时段；
- 行为：静音拒接/挂断、不响铃不通知、拦截记录保存；用户可一键放行/恢复；
- 兜底：若个别 ROM 的 RoleManager 角色不可用，再评估 hook `com.android.phone` / Telecom 的来电筛查路径，不把 hook 当第一实现。

### 8.2 短信拦截（默认短信应用 + 可选 Telephony 兜底）

- 短期：fork/扩展 AOSP Messaging（默认短信 App 角色），在 `SMS_DELIVER` 前做规则过滤与通知抑制，拦截内容进独立「拦截箱」数据库，支持恢复；
- 规则：号码、关键词、正则、验证码/营销短信分类、双卡 SIM 维度、免打扰；
- 长期（系统级、无需替换默认短信 App）：经真机验证后在 `com.android.phone` / `InboundSmsHandler` 或 ROM 侧加前置过滤；未验证前不盲目 hook Telephony。

### 8.3 原生 App 增强（hook 原型 → fork/ROM）

- **快捷原型**：独立 LSPosed 模块，作用域按需包含 `com.android.dialer`、`com.android.messaging`、`com.android.contacts`、`com.android.calendar`、`com.android.deskclock` 等；提供统一设置入口与规则引擎。
- **可增强项（按优先级）**：
  1. 拨号/短信：拦截规则入口、拦截记录页、通知操作、T9 搜索增强；
  2. 日历：农历/节假日/节气、中国节假日调休显示（AOSP 日历弱项），与 L2 小米日历/云同步方案并行评估；
  3. 通讯录：合并重复联系人、分组/黑名单联动；
  4. 时钟/文件/设置：后续按使用频率补，不一次铺开。
- **与 HyperOS 增强模块的区别**：HyperOS 系统 App 闭源，只能 hook；AOSP 有源码，长期应 fork 原生 App 或做 ROM overlay，hook 只作为低门槛原型/过渡方案，避免每个 Lineage 小版本追内部字段。

### 8.4 模块边界与发布

- `redmi-mipay-aosp`：只保留小米账号/云/卡包/钱包/相册等 L1 兼容；不塞入电话短信增强代码；
- `xiaomi-aosp-enhance`：规则引擎（可在 JVM 单测）+ 电话/短信增强 App + 可选的 LSPosed 原型模块；
- `xiaomi-aosp-ux`：启动器/Recents/小窗/控制中心；两个新工程后续可共用一个「系统增强」设置入口，但仓库和构建保持独立；
- 需用户真机测试的项：CallScreeningService 角色授权、来电静音/拒接、默认短信 App 切换、拦截箱恢复、与小米智能卡快捷手势/系统权限无冲突。

---

## 9. 本土化痛点调研（2026-12-27 追加）

完整调研见 [`LOCALIZATION_PAIN_POINTS.md`](LOCALIZATION_PAIN_POINTS.md)，按“现状/缺口/根因/适配方向/优先级”整理，并包含 39 条参考资料。

**调研结论摘要**：
1. 类原生缺的是**系统级默认服务链**（厂商推送、电话短信识别拦截、权限隐私、国内 NTP/captive portal/GPS、OAID、小窗/系统 App 体验），不是单点 APK。
2. “伪装成 Flyme/国内 UI”只对**只看厂商字符串**的 App 有效；应做成**按包名兼容 profile（属性 + 类注入 + 服务桩一致）**，不能全局乱改；对 xaga 优先 HyperOS/MIUI profile。
3. 现有 `module/system.prop` 已全局伪装 HyperOS 属性，但 `miui-compat-fix.jar` 仅注入 9 个 LSPosed 作用域，非作用域 App 看到 MIUI 属性但无类，存在被引到 MIUI 分支后崩溃的风险；需收拢成按包名 profile 或至少做服务一致性。
4. 安全/支付/风控（Play Integrity、银行、微信/支付宝指纹支付）不承诺绕过；只补标准系统服务/SELinux 等可合法修复项，不能的明确降级。
5. 下一批优先：①内网 captive portal/NTP 修复；②兼容 profile 重构；③`xiaomi-aosp-enhance` 电话/短信规则引擎 MVP；④日历农历/节假日兜底；⑤MiPush 系统推送框架 + 通用 OAID Provider 评估。
---

## 10. v1.0.0 落地记录（2026-12-27）

**已完成（源码 + 构建 + JVM 单测，尚未真机验证）**：
- **按应用 HyperOS 兼容 profile**：新增 `HyperOsCompatProfile`，以 LSPosed 作用域作为按应用开关：
  - 小米服务全栈 7 包 → `full-stack`（完整支持库 + 原 TSM/账号 hook）；
  - 其他被用户勾选进作用域的普通 App → `shim-only`（仅前插 `miui-compat-fix` 的 `miui.os.Build` / `MiuiSettings` / `MiuiBuild` 等兼容桩，不注入小米完整支持库、不执行专有 hook）；
  - `android` / `com.android.systemui` → 仅快捷刷卡系统 hook；`com.android.nfc` → 跳过。
- **国内网络/时间默认配置**：`service.sh` 开机写入 `captive_portal_http_url` / `captive_portal_https_url` = `connectivitycheck.platform.hicloud.com/generate_204`、fallback `wifi.vivo.com.cn/generate_204`、`ntp_server=ntp.aliyun.com`，并记录到日志。
- **版本**：模块 `v1.0.0-hyperos-compat`（versionCode 18），LSPosed APK 1.0（versionCode 9），完整包已打包并生成 SHA-256。
- **验证**：`tools/verify-module.py` `[OK]`；`tools/test-hyperos-profile.sh` 34 项通过；`tools/test-quick-swipe.sh` 15 项通过。
- **使用方式**：给某国产 App 开 HyperOS 兼容 profile，只需在 LSPosed 管理器把该 App 加入本模块作用域并重启；无需改模块代码。

**下一步待办（按第 9 节优先级）**：
1. 真机验证 v1.0.0：LSPosed 模块是否自动升级到 1.0；选中一个普通 App 加入作用域后，日志是否出现 `profile=shim-only`，并确认该 App 不崩溃；检查日志 `network settings: ...` 与 Wi-Fi 是否不再误报“网络受限”。
2. 起 `xiaomi-aosp-enhance` 骨架：电话规则引擎 + `CallScreeningService` + 默认短信过滤 MVP + JVM 单测。
3. 日历农历/节假日兜底（CN 小米日历依赖评估 / AOSP 日历补丁）。
4. MiPush 系统推送框架与通用 OAID Provider 方案评估。


---

## 11. v1.1.0 深度优化记录（2026-12-29）

- **per-app HyperOS 身份伪装（`HyperOsIdentity` + `HyperOsIdentityMap`）**：
  - 在 LSPosed 作用域 App 进程内修正 `android.os.Build` 12 个字段（厂商/品牌/机型/设备/主板/版本号/fingerprint/tags/type/INCREMENTAL）并 hook `SystemProperties.get/getInt/getBoolean/getLong`，返回 xaga 国行 HyperOS 属性；
  - 隐藏 `ro.lineage.*`、`ro.modversion`、`ro.cm.version`、`ro.omni.version`、`ro.havoc.version`、`ro.infinity.version` 等自定义 ROM 标识；
  - 不修改 `Build.VERSION.RELEASE` / `SDK_INT`，避免影响 App 对 Android API 级别的判断；
  - 系统框架 / SystemUI 仍只做快捷刷卡 hook；`com.android.nfc` 跳过；小米服务全栈与普通作用域 App 都适用。
- **开机设置补齐**：`captive_portal_detection_enabled=1`、`sync_auto_setting=1` 持久化；service.sh 日志增加 `sync_auto=`。
- **测试**：新增 `HyperOsIdentityMapTest` 32 项；累计 `HyperOsCompatProfileTest` 34 + `HyperOsIdentityMapTest` 32 + `DoubleTapTrackerTest` 15 项通过；`verify-module.py` `[OK]`。
- **尚未真机验证**：需要在真机日志中确认 `identity applied pkg=... fieldsOk=12 fieldsFailed=0 propHookGroups=4`（或至少 propHookGroups>=1），以及目标 App 的 `Build.MODEL/FINGERPRINT` 与 `ro.lineage.version` 已伪装。
