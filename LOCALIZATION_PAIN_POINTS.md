# 类原生 Android 国内本土化痛点调研与适配路线

> 调研日期：2026-12-27
> 目标设备/基线：xaga（Redmi Note 11T Pro+，22041216C）/ Project Infinity-X 4.3（Android 17 / LineageOS 24 基线）/ KernelSU + LSPosed
> 现有工程：`redmi-mipay-aosp`（小米服务兼容底座）、`xiaomi-device-hub`（设备互联）
> 结论先行：类原生在国内“感觉什么都没有”，不是单纯少几个 App，而是缺了国产 UI 多年积累的**系统级默认服务链**：厂商推送/后台治理、电话短信识别拦截、隐私与权限、国内网络时间定位默认配置、OAID/支付/账号生态、小窗与系统应用体验。适配要分层做，不能靠“全局伪装成某个国产 ROM”一把梭。

---

## 1. 为什么大家离不开澎湃 OS / ColorOS / 华为 / 荣耀

国产系统真正留住用户的是“系统替你兜底”的完整服务与细节，而不只是图标皮肤：

- **澎湃 OS / HyperOS**：超级岛（下拉小窗、拖拽分享）、小窗/自由窗口、小爱圈屏与一步直达、跨端互联（含苹果设备消息流转/镜像回复）、相册/日历/天气/相机水印/状态栏等细节；日历还有周视图、节假日标注等本土化优化。[22][23][24]
- **ColorOS**：小布空间/小布建议（从日历、短信、通知、位置、聊天里整理待办，官方称覆盖 700+ 服务场景）、流体设计/动效、流体云、识屏采集/闪速抠图/中转站、跨端互联。[25][26]
- **华为/荣耀及所有国产 ROM 的共同点**：系统级推送通道、应用自启动/后台/链式启动治理、空白通行证/隐私照明弹、骚扰拦截与号码识别、短信分类、国内云服务与账号、NFC 卡包、应用双开、长截图、通话录音、本地化日历/天气/黄页、应用商店与安全检测。

类原生（AOSP / LineageOS）给的是干净、可定制的**框架底座**，默认配置大量面向海外/Google 服务，国内没有 GMS 时更显得“空”。下面逐项拆解可适配的痛点。

---

## 2. 痛点全景（按领域）

> 优先级：P0 = 低成本、高感知、应优先做；P1 = 体验核心，需要中等工程量；P2 = 长周期或依赖私有协议/硬件。

| 领域 | 类原生现状 / 用户感受 | 国内体验缺口与根因 | 适配方向 | 优先级 |
| --- | --- | --- | --- | --- |
| 系统身份与 App 兼容 | 国产 App 识别 ROM 后走错分支、功能缺失甚至闪退 | 开发者用 `Build.MANUFACTURER/MODEL`、`ro.miui.ui.version.name`、`ro.build.version.emui` 等判断厂商系统；AOSP 没有这些属性或值，回退分支不完整；有的 App 还检测 MIUI/HyperOS 系统服务/类是否存在[8][33] | 做“按应用兼容 profile”：系统属性 + Build 字段 + 必要的兼容服务桩一致；先查崩溃堆栈再配置，不做全局无脑伪装 | P0 |
| Root / ROM / 完整性检测 | 银行、金融、风控 App 拒绝运行或限制功能 | Play Integrity 在 Android 13+ 走硬件背书；解锁 BL / 自定义 ROM 通常无法通过设备完整性；部分国产 App 检测 Root/Xposed/开发者选项[30][31][32] | 明确边界：只做应用兼容性修复，不伪造硬件安全证明、不绕过银行/支付风控；对普通 App 提供可开关的隐藏/兼容 profile；给用户清楚的风险提示 | P0（边界项） |
| 厂商推送 | 通知延迟/收不到，App 各自保活耗电 | 小米官方 FAQ：非 MIUI 系统上接入 MiPush 的 App 需自身驻留后台，且每个 App 各建一条通道；MIUI 才走系统共享通道。HMS/OPPO/vivo/荣耀推送也依赖各自系统服务[4][5] | 类似 MiPushFramework：在非 MIUI 上提供系统级 `com.xiaomi.xmsf` 推送代理，尽量收编各 App 的 `XMPushService`；后续评估 HMS/其他厂商推送桥；白名单/自启配套[4][6] | P0 |
| 后台 / 自启动 / 链式启动 | 类原生没有国产式自启动管理；流氓 App 互相拉起、后台耗电[35] | AOSP 有后台限制与 AppOps，但缺少统一的“自启动/关联启动/后台行为”可视化管理与策略；国产 App 常依赖链式唤醒 | 系统增强层增加“自启动/关联启动/后台行为管理”；结合冻结、断网、省电策略；与推送框架协同，避免误杀推送通道[35] | P1 |
| 电话 | 无号码识别/黄页、无骚扰拦截、无 T9 拼音拨号、常无通话录音[1][3][17][18] | AOSP Dialer 功能极简；号码标记依赖云端黄页/号码库，T9 依赖中文索引，通话录音受地区/设备配置限制 | ① 标准 `CallScreeningService` 做本地黑/白名单、前缀、SIM/时段拦截；② 号码标记可接公开/自建库（注意合规）；③ T9 拼音索引；④ 通话录音按设备支持评估（法律合规） | P0 |
| 短信 | 短信堆在一起，无分类/验证码识别/关键词拦截/静默接收[1][3][17] | AOSP Messaging 没有国内短信分类与营销/通知/验证码识别，也没有关键词规则拦截 | 增强 AOSP Messaging 或独立默认短信 App：分类、验证码提取、关键词/正则/号码/SIM/时段拦截、拦截箱；系统级过滤后续再下沉 Telephony[17] | P0 |
| Wi-Fi 联网检测（Captive Portal） | Wi-Fi 明明能上网却显示“网络受限/感叹号” | AOSP/LineageOS 默认探测 `connectivitycheck.gstatic.com`，国内网络常无法访问或被重定向，导致误判[12][13][14] | 修改 `captive_portal_*` 设置为国内可达的 204 端点（或自建/可信服务），并保留强制门户登录能力[12][14] | P0 |
| 时间同步（NTP） | 时间不准/首次联网校时慢 | AOSP 默认 NTP 为 `time.android.com`（Google Public NTP 别名）[15]；国内连接不稳定 | 设置 `settings put global ntp_server ntp.aliyun.com` 或 ROM 配置国内 NTP；GPS `gps.conf` 同步改国内 NTP[13][14][15] | P0 |
| GPS / AGPS 定位 | 冷启动慢、搜星慢、定位漂移 | 设备 `gps.conf` 默认 SUPL/XTRA/NTP 指向海外/高通服务器；国内网络下 XTRA 注入失败[16] | 按设备配置国内可达 SUPL/NTP，校验 XTRA 下载与 CA；按机型实测后写入模块/ROM overlay[16] | P1 |
| OAID / 补充设备标识 | 国内广告/统计/风控 SDK 拿不到 OAID 或返回空[9] | 国内有移动安全联盟（MSA）补充设备标识体系 OAID/VAID/AAID；AOSP 无系统级 OAID 服务，依赖厂商实现或 MSA SDK[9][33] | 提供系统级 OAID Provider（可参考开源 `Android_CN_OAID` 思路，注意隐私/重置/用户关闭追踪语义）；现有 `IdProviderImpl` 只覆盖小米作用域，需做成通用系统服务 | P0/P1 |
| 权限与隐私 | 缺少“空白通行证/照明弹/拦截网”式控制；应用能读相册/联系人/设备标识[1][10][11] | MIUI 隐私体系包含敏感权限记录、后台相机/录音限制、剪贴板权限、空白通行证（给 App 空数据但可继续用）、隐匿面具（分享照片抹 EXIF）[10][11][39]；AOSP 有权限控制与照片选择器，但缺少面向国产 App 的“假数据/空数据”策略与链式启动治理 | 系统增强层做权限/隐私中心：空联系人/空相册/空设备标识（需明确告知用户）、敏感权限调用记录、剪贴板保护、分享抹 EXIF；不要伪装成安全认证 | P1 |
| 日历 | 原生日历单薄：无农历/节假日/调休/节气等[3][17] | AOSP 日历不含中国市场日历数据，国产 ROM 普遍内置农历、法定节假日、调休、周视图、星座等[17][23] | ① 优先移植/适配 CN 小米日历（账号/云同步能力待验证）；② 备用方案：fork AOSP 日历/Etar 接入农历/节假日库；③ 与小米账号/云服务打通日程同步 | P0/P1 |
| 天气 / 时钟 | 类原生常连天气 App 都没有；时钟无天气/节假日[2][3][18] | 国产 ROM 自带天气、时钟、闹钟（节假日/倒班等）并整合桌面小部件[2][23] | 先做独立天气/时钟小部件或增强 AOSP Clock；可接国内天气源（注意 API 合规）；先补桌面小部件与日历联动 | P1 |
| 系统原生 App 增强 | 拨号/短信/通讯录/日历/时钟功能缺；长截图、通话录音、识屏、扫描等特色缺失[1][3][36] | AOSP App 只做基础功能；国产 ROM 有长截图、识屏（大爆炸/传送门）、文档扫描、通话录音、应用双开等[1][22][36] | 独立 `xiaomi-aosp-enhance`：先规则引擎+电话/短信；再日历/通讯录；后续长截图/识屏/扫描等按优先级；hook 做原型，稳定后 fork/ROM overlay | P1 |
| 应用双开 / 多用户 | AOSP 没有面向国内 App 的“双开”体验 | 国产 ROM 内置应用双开（基于多用户/工作资料/特殊目录）；AOSP 只能靠第三方容器/工作资料，兼容性和通知体验参差[38] | 基于 Android 工作资料/多用户 + 启动器图标整合；或系统增强模块提供受控克隆；注意数据隔离和安全声明 | P1/P2 |
| 小窗 / 自由窗口 / 最近任务 | 类原生手机默认隐藏 freeform，最近任务要手动点菜单；没有澎湃式“卡片上滑变迷你窗” | AOSP 本身支持 freeform 配置（`config_freeformWindowManagement` + `enable_freeform_support` + `force_resizable_activities`），但手机厂默认不启用，且 Launcher/Recents 没有手势入口[27][28]；Android 17 又引入 App Bubbles / desktop interactive PiP 等新窗口能力[29] | 新工程 `xiaomi-aosp-ux`：先解锁 freeform 基础能力，再 fork Launcher3 Quickstep，把 Recents 卡片上滑改为“进入自由小窗”；对接 `native-window`；成熟后 ROM 内置[27][28][29] | P1（新 UX 工程） |
| 超级岛 / 流体云 / 焦点通知 | 类原生通知栏只有普通通知，缺少实时活动胶囊/岛 | 国产 ROM 将打车、外卖、导航、录屏、音乐等做成实时活动/胶囊，支持展开/拖拽分享[22][24][25] | 系统 UI 层做 Live Activity/焦点通知服务 + 胶囊 UI；先支持设备互联/录屏/音乐等自有场景；可基于 Android 17 通知/ProgressStyle 等能力评估 | P2 |
| 控制中心 / 快捷设置 | AOSP 快捷设置样式老旧、设备控制弱 | 国产系统控制中心大磁贴、设备互联/米家/卡包/小窗入口一体化 | 与 `xiaomi-aosp-ux` 一起重做 Quick Settings / 控制中心，把 `xiaomi-device-hub` 4×2 小部件、卡包快捷入口、设备控制统一接入 | P2 |
| 字体 / 图标 / 动效 / 主题 | AOSP Material 风格与国产审美差距明显 | 国产 ROM 有定制字体（MiSans/OPPOSans/HarmonyOS Sans）、图标、动效、超级壁纸/息屏、锁屏画报 | 系统 UX 工程做字体/图标包/动效；先做可叠加的字体与图标资源（注意字体许可证），不急于全量重写 | P2 |
| NFC 交通卡 / 门禁卡 / 钱包 | 类原生默认无公交卡/门禁卡 | 依赖 eSE/OMAPI/TSM/安全芯片；AOSP NFC 无厂商 TSM 与卡包 | 现有 `redmi-mipay-aosp` 已移植 CN MITSMClient + NfcCompat + OMAPI 补丁；继续真机验收交通卡/门禁卡，并做快捷刷卡入口 | P0（已有基础） |
| 相册 / 云服务 / 云盘 | 类原生无小米账号/云相册/云盘 | 依赖小米账号、云服务、相册同步与安全验证 | 现有 `redmi-mipay-aosp` 已移植 CN 账号/云服务/云盘/相册；待用户完成安全验证闭环云同步[2] | P0（已有基础） |
| 设备互联 / 米家 / 健康 / 穿戴 / 耳机 | 类原生完全没有 | 小米私有协议未开源；跨端协同、米家通知、健康/手环/耳机依赖私有 SDK/系统服务 | 已有 `xiaomi-device-hub`：4×2 小部件、QS 磁贴、局域网 miIO、设备控制面板；MiPush 米家通知桥按 Athens 路线评估；健康/穿戴/耳机暂缓[4] | P1/P2 |
| 相机 | 类原生相机功能/算法弱，MiuiCamera 不一定能跑 | MiuiCamera 依赖设备私有相机 HAL/MIUI 相机服务与算法库，xaga 类原生移植难度高；Lineage 可用 Aperture/GCam | 优先 Aperture/GCam + 相册/水印整合；评估 Athens/设备树是否已有 MiuiCamera 兼容；不盲移导致主摄不可用 | P2 |
| 微信/支付宝指纹支付 | 类原生不能用指纹支付或需要额外服务 | 微信 SOTER、支付宝 IFAA 需要厂商系统服务与 TEE/设备适配；部分 LineageOS 设备缺 SELinux 放行/Soter 服务[19][20][21]；解锁 BL 导致 TEE 失效时更难 | 真机检查 Soter/IFAA 服务与 SELinux；能补系统服务则补，不能则明确提示用密码支付；不通过 hook 绕过支付安全 | P1（设备相关） |
| 应用商店 / 安装 / 安全 | 无预装国内应用商店/安全检测 | 国产 ROM 有应用商店、病毒扫描、安装拦截；类原生用户需要自行装 APK/商店 | 可选预装合规应用商店/开源商店；做安装包校验与权限提示；不内置来源不明 APK | P2 |
| 通话录音 / 长截图 / 识屏 / 文档扫描 | 原生功能缺，用户需装第三方[1][3][36] | AOSP 缺厂商特色工具；第三方 App 有隐私/权限顾虑 | 系统增强层按优先级做：识屏/OCR（可离线）、长截图（SystemUI 扩展）、通话录音（按设备/法律）、文档扫描；先做 OCR/识屏，因为可跨 App 复用 | P1/P2 |

---

## 3. “伪装成 Flyme / 国内 UI”到底能解决什么、不能解决什么

### 能解决
- **只做 ROM/厂商字符串判断的 App**：例如读取 `ro.miui.ui.version.name`、`ro.build.version.emui`、`Build.MANUFACTURER/MODEL` 后选择 UI 分支/功能开关的 App，提供对应属性可以避免走错分支或闪退。[8][33]
- **需要 MIUI/HyperOS 基础类名的 App**：如通过反射调用 `miui.os.Build`、`com.xiaomi.account.utils.MiuiBuild` 等；需要同时提供兼容类（现有 `redmi-mipay-aosp` 的 `miui-compat-fix.jar` 已做类似工作）。
- **推送/系统服务误判**：例如 MiPush 相关组件判断是否 MIUI（已有 MiPushZygisk 等模块用 Zygisk 按进程伪装 Xiaomi 属性，让推送框架在非 MIUI 上工作）。[6]

### 不能解决 / 有风险
1. **服务不匹配反而更糟**：如果伪装成 Flyme/ColorOS，App 会走 Flyme/ColorOS 专属分支并尝试调用对应系统服务/类，但 AOSP 没有这些服务，可能从“能用但功能少”变成直接崩溃。对 xaga（小米硬件）而言，**HyperOS/MIUI profile 最自然**，但仍要补 MIUI 类/服务桩，且应“按应用启用”。[33]
2. **全局属性与按作用域注入错位**：当前 `redmi-mipay-aosp/module/system.prop` 已全局写入 `ro.miui.ui.version.name=OS4`、`ro.mi.os.version.*`、`ro.product.mod_device=xaga` 等；但 `miui-compat-fix.jar` 只通过 LSPosed 注入到选中的 9 个作用域。不在作用域内的 App 会看到“HyperOS 属性”，却找不到 MIUI 类，存在被诱导进入 MIUI 分支后崩溃的风险。下一步应把“属性伪装、类注入、服务桩”绑定为**同一套按包名生效的兼容 profile**，或至少评估是否收窄全局属性。
3. **安全/支付/风控类检测**：银行 App、金融风控、微信/支付宝指纹支付、Play Integrity 涉及 TEE/硬件背书/系统完整性，属性伪装无法可靠绕过，也不应作为绕过安全机制的目标。[19][20][21][30][31][32] 合理做法是：能用标准服务补齐的（例如 Soter/IFAA 服务、SELinux 策略）就补；不能的明确降级为密码/不支持，不承诺“伪装蒙混过关”。
4. **OAID 现有实现只是伪随机派生**：`IdProviderImpl` 当前用 Android ID 做 SHA-256 派生 16 位 ID，只能给小米 App 提供稳定占位；国内第三方 SDK 多数通过 MSA SDK / 系统服务获取 OAID，需要独立系统级 OAID Provider，并支持用户重置/关闭追踪语义。[9][33]

---

## 4. 分层适配架构建议

```
L0 系统底座：LineageOS 24 / Android 17（保持可升级）
L1 兼容与基础设施层（KernelSU + LSPosed）
   - 小米账号/云/钱包/卡包/相册（redmi-mipay-aosp）
   - 网络/时间/定位默认配置（captive portal、NTP、gps.conf）
   - 推送框架（MiPushFramework / 后续 HMS 桥）
   - OAID Provider、权限/隐私增强
   - 按应用兼容 profile（属性 + 类注入 + 服务桩）
L2 AOSP 原生 App 增强层（新工程 xiaomi-aosp-enhance）
   - 电话拦截 / 短信拦截（CallScreeningService / 默认短信 App）
   - 拨号 T9、号码识别、短信分类、验证码
   - 日历农历/节假日、通讯录、时钟、文件
   - 长截图/识屏/OCR/通话录音等系统工具
L3 系统 UX 层（新工程 xiaomi-aosp-ux）
   - Launcher + Recents + “上滑变自由小窗”
   - 控制中心/超级岛/流体云/快捷设置
   - 字体/图标/动效/主题
L4 跨端与生态（xiaomi-device-hub 等独立 App）
   - 4×2 设备互联小部件、QS 磁贴、设备控制面板
   - 米家通知桥、健康/穿戴/耳机（有公开能力再推进）
```

**原则**：
- 每个模块独立可卸载/可回退；不把新 UX/增强代码塞进卡包模块；
- 先做标准 API（CallScreeningService、默认短信 App、OAID Provider、系统属性配置），不足再用 LSPosed 原型，长期稳定后 fork AOSP App / ROM overlay；
- 任何伪装/隐私假数据都只做“兼容”，不绕过安全认证与支付风控；所有规则/数据本地保存、可查看、可恢复。

---

## 5. 建议实施顺序（下一步）

### 第 1 批：低成本高感知（可先做，真机窗口集中验收）
1. **国内网络/时间默认配置**：captive portal 改国内可达地址；NTP 改 `ntp.aliyun.com`；校验 Wi-Fi 不再误报“网络受限”；真机测“强制门户登录”不被破坏。[12][14][15]
2. **兼容 profile 重构**：把现有全局 HyperOS 属性与 9 作用域的兼容类注入统一为可配置 profile；先做“属性 + 类 + 服务桩”一致化，避免未注入 App 被误导；记录每个 App 的检测点/崩溃堆栈；区分“UI 伪装”与“安全风控”，不承诺后者。
3. **电话/短信增强 MVP**：`xiaomi-aosp-enhance` 先落规则引擎（号码/关键词/正则/SIM/时段/黑白名单）+ CallScreeningService + 默认短信过滤 + 拦截箱 + JVM 单测；真机验证角色授权/默认短信切换。
4. **日历本土化**：分析 CN 小米日历依赖与同步适配；同时准备 AOSP 日历/Etar 的农历/节假日/调休补丁作为不依赖小米账号的兜底。
5. **推送与 OAID**：评估接入 MiPushFramework 方案（或自建等价 `com.xiaomi.xmsf` 系统推送代理）；实现通用 OAID Provider（可参考开源实现思路，支持重置/关闭追踪）。[4][9][33]

### 第 2 批：隐私/后台/工具增强
- 权限/隐私中心：敏感权限记录、剪贴板保护、空白联系人/空相册、分享抹 EXIF；
- 自启动/关联启动/后台行为管理 + 冻结/省电策略；
- T9 拨号、短信分类/验证码、号码标记（合规号码库）、通话录音（设备支持时）；
- 长截图/识屏 OCR/文档扫描（先做 OCR 服务，统一给系统和 App 调用）。

### 第 3 批：系统 UX（`xiaomi-aosp-ux`）
- U0 源码验证：LineageOS 24 `Launcher3Quickstep` Recents 手势 + freeform 启动路径；确认 `enable_freeform_support` / `force_resizable_activities` 在 Infinity-X 4.3 的实际表现；评估 Android 17 App Bubbles/desktop PiP 可复用点。[27][28][29]
- U1 Recents 卡片上滑 → 自由小窗；保留其他方向关闭任务；真机验收旋转/分屏/返回全屏/关闭；
- U2 Launcher/Recents 视觉重做 + 设备互联 4×2 小部件、卡包快捷入口；
- U3 控制中心/超级岛/流体云/统一小米中心入口；
- U4 成熟后再考虑平台签名系统包或 LineageOS 24 派生 ROM。

---

## 6. 参考资料

[1] 类原生安卓真的适合你吗（B 站）— https://www.bilibili.com/read/cv25854413/
[2] 做好优化、选好软件，改善 Android 类原生 ROM 的使用体验（少数派）— http://www.shturl.cc/1dc30027f4449562b7eccc850ab0b179
[3] 红米 K40 刷 Pixel Experience Android 12 体验（V2EX）— https://v2ex.com/t/850511
[4] MiPushFramework（Xposed Module Repository）— https://modules.lsposed.org/module/io.github.magisk317.mipush/
[5] 推送常见问题汇总（小米澎湃 OS 开发者平台）— https://dev.mi.com/xiaomihyperos/documentation/detail?pId=1545
[6] MiPushZygisk（GitLab）— https://gitlab.com/magisk3171/MiPushZygisk/-/tree/beta
[7] Device Faker（KernelSU Modules）— https://modules.kernelsu.org/en/modules/device_faker/
[8] Android 适配：判断机型和系统（掘金）— https://juejin.cn/post/7241056943388983356
[9] 移动安全工作委员会 / 补充设备标识体系 — https://msa-alliance.cn/
[10] MIUI 12 安全与隐私白皮书（PDF）— https://cnbj3-fusion.fds.api.xiaomi.com/privacy-station/pc/files/privacy.pdf
[11] MIUI 12 评测：照明弹/拦截网/隐匿面具（腾讯新闻）— https://new.qq.com/rain/a/TEC2020042900096300
[12] 关于 Android 网络图标感叹号及解决办法 — https://www.noisyfox.io/android-captive-portal.html/comment-page-9
[13] 刷入 LineageOS 后无法联网：captive portal / NTP / gps.conf — https://cyrus-studio.github.io/blog/posts/%E5%88%B7%E5%85%A5-lineageos-%E5%90%8E%E6%97%A0%E6%B3%95%E8%81%94%E7%BD%91%E4%B8%80%E6%96%87%E8%A7%A3%E5%86%B3ip%E9%85%8D%E7%BD%AE%E5%A4%B1%E8%B4%A5%E4%B8%8E%E7%BD%91%E7%BB%9C%E5%8F%97%E9%99%90/
[14] 解决 LineageOS 提示网络受限问题（掘金）— https://juejin.cn/post/7415197896512716854
[15] 网络时间检测（AOSP 官方文档）— https://source.android.google.cn/docs/core/connect/time/network-time-detection?hl=zh-cn
[16] 第二版 GPS 修复（一加社区）— https://bbs.oneplus.com/thread/5582109
[17] 类原生补全计划（什么值得买）— https://post.m.smzdm.com/p/axo48qd9/
[18] 有朋友在国内长期使用 Pixel 手机的吗（V2EX）— https://v2ex.com/t/990531
[19] Wechat fingerprint payment is not working（LineageOS GitLab issue #4701）— https://gitlab.com/LineageOS/issues/android/-/work_items/4701
[20] 微信、支付宝指纹支付的 Magisk 模块（搜狐/移动支付网）— https://www.sohu.com/a/309890788_115785
[21] 微信支付用户使用手册：指纹支付条件 — https://pay.weixin.qq.com/doc/user/4021838371
[22] 小米澎湃 OS 3 发布：超级岛、新桌面锁屏、超级小爱（腾讯新闻）— https://new.qq.com/rain/a/20250828A05MAD00
[23] 小米澎湃 OS 3 正式版推送公告（小米社区）— https://web.vip.miui.com/page/info/mio/mio/detail?postId=51111303
[24] 小米澎湃 OS 3 发布：全面接入苹果生态（新浪科技）— https://finance.sina.com.cn/tech/mobile/n/n/2025-08-28/doc-infnppuc5018289.shtml
[25] ColorOS 官网 — https://www.coloros.com/
[26] ColorOS 17 发布，OPPO 想让 AI 往前一步（爱范儿）— https://www.ifanr.com/1680691
[27] Android Developer options: Enable freeform windows（9to5Google）— https://9to5google.com/2024/12/31/advanced-developer-options-android/
[28] Support multi-window（AOSP 官方文档）— https://source.android.google.cn/docs/core/display/multi-window
[29] Android 17 is Here: App Bubbles / desktop interactive PiP（Android Developers）— https://developer.android.google.cn/blog/posts/android-17-is-here?hl=en
[30] Banking App Not Working on GrapheneOS or LineageOS?（DEV）— https://dev.to/alanwest/banking-app-not-working-on-grapheneos-or-lineageos-skip-playintegrityfix-18n7
[31] Running banking apps and other suspects on Custom ROMs with root — https://blog.cubieserver.de/2025/running-banking-apps-and-other-suspects-on-custom-roms-with-root/
[32] ColorOS 解锁后功能是否正常（小众软件论坛）— https://meta.appinn.net/t/topic/84505/1
[33] Android_CN_OAID README（Gitee）— https://gitee.com/pigadmin/Android_CN_OAID/blob/master/README.md
[35] 一个盲人用户对原生安卓的反馈（酷安）— https://www.coolapk.com/feed/74897254
[36] 原生安卓有哪些地方需要改进（EEWorld）— https://news.eeworld.com.cn/xfdz/article_2018021181226.html
[37] 到底有多少人的小米刷了 EU 或者海外版（V2EX）— https://staging.v2ex.com/t/917471?p=1
[38] 应用多开分身（Xposed Module Repository）— https://modules.lsposed.org/module/io.github.ajnb66.multiclone/
[39] MIUI 12 隐私：隐匿面具/安全分享（小米社区）— https://web.vip.miui.com/page/info/mio/mio/detail?postId=19629365&app_version=dev.20051