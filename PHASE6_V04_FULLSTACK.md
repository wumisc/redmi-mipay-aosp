# Phase 6 · v0.4 全栈模块（小米账号 + 云服务 + 智能卡 + 钱包）刷入与验证手册

> 目标机：REDMI K90 至尊版 `warsaw` / `M332BF` / Android 17 / HyperOS 4.0.11.0.XHPCNXM 基线
> 目标 ROM：LineageOS 24（`warsaw-v2-20261215-flashable.zip`，Android 17，内置 KernelSU Next v3.4.2）
> 对应模块：`dist/redmi-mipay-aosp-poc-v0.4-fullstack-los24-poc.zip`
> 状态：**静态构建 + 自检通过；尚未真机验证**（当前无设备环境）。刷机有变砖/数据丢失风险，先读完全文。

## 0. v0.4 比 v0.3 多了什么

| 能力 | v0.3 | v0.4 |
|---|---|---|
| 智能卡 `MITSMClient` / `NQNfcNci` / `MIpay` / `MINextpay` / `UPTsmService` | ✅ | ✅（签名改对） |
| 小米账号 `com.xiaomi.account` R-26.09.28.01 | ❌ | ✅（muyu 同版资产） |
| 小米云服务 `com.miui.cloudservice` 1.12.0.10.50 | ❌ | ✅ |
| `micloud-sdk.jar` + 权限 XML + `MuyuMiCloudPerms.apk` | ❌ | ✅ |
| 签名 | testkey（**错误**） | **Lineage nfc 证书**（`fae9122a…`），与 `NfcNciApex` / `android.uid.nfc` 匹配 |
| MIUI 类兼容 | 仅合并 dex 到 `com.xiaomi.nfc.jar` | 合并 dex + **LSPosed 模块 `io.github.wumisc.xiaomiport`**：`pathList.dexElements` 前插兼容桩、parent 注入框架 jar、TSM 设备/版本 hook |
| NFC 替换 | `.replace` 隐藏 AOSP NfcNci | 检测 LOS 24 的 NFC APEX `com.android.nfcservices`：`mount --bind` 覆盖 APK + overlay `/apex/.../lib64`；无 APEX 时走 system_ext |
| 开机自动化 | 建目录 | `service.sh`：装 LSPosed 模块 / 权限 APK、`--force-queryable` 重装账号云服务、批量授权、记录诊断日志 |

## 1. 刷前准备与清理

1. 已刷好 LOS 24 并能开机进系统；确认 `adb shell su -c id` 返回 `uid=0(root)`。
2. **卸载冲突模块并清理旧签名记录**：如果之前装过 `muyu_xiaomi_account`、其他小米账号/云服务模块、旧版 `redmi-mipay-aosp-poc`（v0.1/v0.2/v0.3），先在 KernelSU Manager 里卸载并重启。**特别注意**：v0.3 用的是 LOS testkey、muyu 用的是 MIUI 原签，而 v0.4 统一用 Lineage **nfc 证书**；如果这些旧包曾开机被 PMS 记录过，`android.uid.nfc` / `com.miui.cloudservice` 的共享 UID 可能残留旧签名，导致 v0.4 的 NQNfcNci / MITSMClient / Account / Cloud 因 `INSTALL_FAILED_SHARED_USER_INCOMPATIBLE` 扫不进去。最稳妥的做法：
   - 卸载旧模块并重启一次（让 LOS 自带 AOSP NfcNci 先接管 `android.uid.nfc`）；
   - `adb shell pm uninstall com.miui.tsmclient`、`pm uninstall com.xiaomi.account`、`pm uninstall com.miui.cloudservice`、`pm uninstall com.muyu.micloudperms`（卸载旧的 `/data/app` 更新副本；没有则忽略报错）；
   - 仍不行就重刷 LOS 或 `fastboot format userdata` 清 data 后再刷 v0.4（eSE 里的卡不受影响，但会丢普通数据，先备份）。
3. **LSPosed 环境**：需要可用的 LSPosed（Zygisk 方案，如 Zygisk Next + LSPosed；或你当前 KernelSU 里已装好的 LSPosed）。本模块会安装自己的 LSPosed **模块 APK**，但不会替你安装 LSPosed 框架管理器。
4. **不要清 eSE / 格式化安全区**；刷机前确认原厂小米钱包里能看到你的交通卡/门禁卡。
5. 备份数据；准备 `adb`、`platform-tools`。
6. 确认 NFC 基线：`adb shell pm path com.android.nfc`、`adb shell getprop ro.hardware.nfc`、`adb shell service list | grep -iE 'nfc|secure_element|nxp'`，把输出留档（刷后对比）。

## 2. 刷入 v0.4 模块

```bash
adb push redmi-mipay-aosp-poc-v0.4-fullstack-los24-poc.zip /sdcard/
```

打开 KernelSU Manager → 模块 → 从本地安装 → 选择该 zip → 重启。

**首次开机不要立刻操作**：`service.sh` 等 `sys.boot_completed=1` 后才工作（最多约 90 秒），会自动：
- 安装 `MuyuMiCloudPerms.apk`（若未装）；
- 把 `XiaomiPortLsposed.apk` 安装为普通应用（若未装）；
- 对 `com.xiaomi.account` / `com.miui.cloudservice` 执行 `pm install -r --force-queryable`（若尚未 override）；
- 批量授予权限、加 Doze 白名单；
- 把关键包 `pm path` 写入 `/data/adb/redmi-mipay-aosp-v04.log`。

首次开机后检查服务脚本日志：

```bash
adb shell su -c 'cat /data/adb/redmi-mipay-aosp-v04.log'
```

正常应看到：
- `post-fs-data begin` → `overlay ok: /system_ext/...` → `NFC mode: APEX replacement` 或 `NFC mode: system_ext app`
- `service begin` → `LSPosed module installed, reboot later and enable in LSPosed manager`
- 各包 `pm path ... -> /system_ext/...`（Account/Cloud 重装后可能变为 `/data/app/...`，属正常）

若日志里 `overlay failed` / `bind APEX apk failed` / `WARN package not registered by PMS`，先停下来把日志发我，不要继续。

## 3. 在 LSPosed 管理器启用兼容模块（必须）

1. 打开 LSPosed 管理器 → 模块 → 找到 **「小米服务栈兼容模块」**（包名 `io.github.wumisc.xiaomiport`，版本 0.4）→ 启用。
2. 勾选作用域（6 个，全部）：
   - `com.xiaomi.account`（小米账号）
   - `com.miui.cloudservice`（小米云服务）
   - `com.miui.tsmclient`（智能卡 / 公交卡）
   - `com.mipay.wallet`（小米钱包）
   - `com.miui.nextpay`（小米聚合支付）
   - `com.android.nfc`（NFC 服务；列表中可能显示为「NFC」或 `NQNfcNci`）
3. **重启手机**（必须重启后 Xposed hook 才生效）。
4. 重启后确认 LSPosed 日志里有 `XiaomiPort: handleLoadPackage:` 和 `prepend compat dex ok`。

> 如果 LSPosed 管理器里看不到 `io.github.wumisc.xiaomiport`：看 `/data/adb/redmi-mipay-aosp-v04.log` 里 LSPosed 模块是否安装成功；失败可手动安装 `/data/adb/modules/redmi-mipay-aosp-poc/files/XiaomiPortLsposed.apk`（用文件管理器或 `adb install`）。
> 如果作用域列表里找不到 `com.android.nfc`（系统应用默认可能被隐藏）：在 LSPosed 管理器右上角菜单/设置里打开「显示系统应用」再勾选。

## 4. 刷后检查（先检查，再开钱包）

```bash
# 1) NFC 实际生效路径
adb shell pm path com.android.nfc
# APEX 模式预期：/apex/com.android.nfcservices/.../NQNfcNci.apk
# 非 APEX 预期：/system_ext/priv-app/NQNfcNci/NQNfcNci.apk
adb shell dumpsys package com.android.nfc | grep -E 'versionName|userId|sharedUser|signatures|codePath'

# 2) 组件是否被 PMS 识别
adb shell pm path com.miui.tsmclient
adb shell pm path com.mipay.wallet
adb shell pm path com.miui.nextpay
adb shell pm path com.unionpay.tsmservice.mi
adb shell pm path com.xiaomi.account
adb shell pm path com.miui.cloudservice
adb shell pm path com.muyu.micloudperms
adb shell pm path io.github.wumisc.xiaomiport

# 3) 账号/云服务 force-queryable 状态
adb shell dumpsys package com.xiaomi.account | grep -i queryable
adb shell dumpsys package com.miui.cloudservice | grep -i queryable

# 4) 关键日志
adb shell su -c 'cat /data/adb/redmi-mipay-aosp-v04.log'
adb shell su -c 'logcat -b all -d | grep -iE "XiaomiPort|Xposed|LSPosed|NfcService|MITSM|tsmclient|ClassNotFound|NoClassDefFound|avc: denied" | tail -n 300'
```

**关键通过标准**
- `com.android.nfc` 的 `versionName` 是 MIUI `NQNfcNci` 的版本（Android 17 / 37），`signatures` 为 `fae9122a…`（与 `com.miui.tsmclient` 同签、同 `android.uid.nfc`）。
- `com.xiaomi.account`、`com.miui.cloudservice`、`com.miui.tsmclient` 均能 `pm path` 找到，无扫描失败。
- LSPosed 日志有 6 个包的 `handleLoadPackage: ...` 与 `prepend compat dex ok`。
- 日志里没有 `ClassNotFoundException` / `NoClassDefFoundError`（尤其是 `miui.*`、`miuix.*`、`com.xiaomi.account.utils.MiuiIntent`）和 `avc: denied`（`nfc`、`ese`、`tee`、`nxp`）。

## 5. 功能验证顺序

1. **先登录小米账号**：打开「小米账号」→ 登录（可先开飞行模式再关，保证账号服务已启动）。若验证码/登录失败，抓 `logcat` 里 `XiaomiPort`、`com.xiaomi.account` 的栈。
2. **再打开小米钱包 / 智能卡**：确认能看到公交卡/门禁卡入口、卡片列表；不要开新卡，先看已有卡片是否显示。
3. **NFC 开关**：打开/关闭 NFC，确认 `NfcService` 不崩、NFC 设置页不闪退。
4. **小额验证**：用一张余额小的交通卡做一次充值；成功后再闸机贴刷。
5. **门禁卡**：先看已有门卡能否模拟；不要覆盖唯一实体门卡。
6. **稳定性**：重启 3 次 + 灭屏 1 小时后再测 NFC/钱包。

## 6. 故障定位速查

| 现象 | 先看什么 | 可能处理 |
|---|---|---|
| 开机后 `pm path com.android.nfc` 还是 AOSP 路径 | `/data/adb/redmi-mipay-aosp-v04.log` 里 `bind APEX apk` / `hide ok` / `overlay ok` | APEX bind 被 KSU 拦：把 `NFC mode` 与 `mount` 输出发我；v0.4 需真机日志再调整 |
| `NfcService` 崩溃 / 循环重启 | `logcat -b all -d | grep -E "NfcService|NQNfcNci|sn100|linker"` | 先禁用模块回退（见 §7）；常见为 native 库加载或 APEX overlay 失败 |
| `com.miui.tsmclient` 没被 PMS 扫描到 | 日志 `pm path com.miui.tsmclient -> NOT_FOUND`；`logcat | grep -i "PackageManager.*mit"` | 可能是 `uses-library` / 权限 XML / 签名冲突（`INSTALL_FAILED_SHARED_USER_INCOMPATIBLE`）；把完整 logcat 发我 |
| 小米账号登录崩溃 | `XiaomiPort` 是否 `prepend compat dex ok`；堆栈里缺哪个 `miui.*` 类 | 先确认 LSPosed 已启用并勾选 `com.xiaomi.account`；把堆栈发我补 compat 桩 |
| 小米钱包提示「非小米设备」/ 版本错误 | `XiaomiPort` 里 `DeviceInfoImpl.getDeviceModel` / `o4.d/f` hook 日志 | 可能 TSM 还有别的版本/机型校验，发我 logcat 我补 hook |
| TSM 开卡/充值被服务端拒 | logcat 里 `mitsmsdk` / `tsmclient` 请求错误码；TSM 日志 | 服务端风控；先换新卡/小额卡测试，别刷唯一主卡 |
| 权限被拒 | `dumpsys package <pkg> | grep -i permission`；`avc: denied` | 补 `pm grant` / 权限 XML / `sepolicy.rule` |

## 7. 回退

- 模块为 systemless：KernelSU Manager 里**禁用或卸载 `redmi-mipay-aosp-poc` 模块并重启**即可恢复 LOS 默认 NFC。
- 若开机异常或 NFC 崩溃导致进不了桌面，可进 recovery / `adb shell su` 后：

```bash
adb shell su -c 'touch /data/adb/modules/redmi-mipay-aosp-poc/disable'
adb reboot
```

- LSPosed 模块 `io.github.wumisc.xiaomiport` 可在 LSPosed 管理器停用，或 `adb uninstall io.github.wumisc.xiaomiport`；`MuyuMiCloudPerms` 可 `adb uninstall com.muyu.micloudperms`。
- `pm install -r --force-queryable` 把账号/云服务更新到 `/data/app` 后，卸载模块重启一般会回到系统原本状态；若要彻底清除小米账号/云服务数据，在系统设置里卸载更新并清除数据（会丢登录态，卡数据在 eSE 不受影响）。

## 8. 回传给我分析的文件

1. `/data/adb/redmi-mipay-aosp-v04.log`
2. `adb shell pm path com.android.nfc`、`dumpsys package com.android.nfc` 关键段
3. `adb shell su -c 'logcat -b all -d' > logcat-all.txt`（复现问题后立刻抓，尽量包含第一次开机到崩溃的全段）
4. 小米账号 / 小米钱包界面截图（含报错弹窗）
5. `adb shell su -c 'sh /data/local/tmp/collect-los-nfc-logs.sh' > los-nfc-logs.txt 2>&1`
6. 如果进不了系统：KernelSU / recovery 里能否读取 `/data/adb/redmi-mipay-aosp-v04.log`，以及 `ls -la /apex/com.android.nfcservices` 的输出。

## 9. 已知风险（先看再刷）

- **尚未真机验证**：APEX 内 APK bind + lib64 overlay 是否被 KernelSU 允许、PMS 是否接受 APEX 内替换后的同签名 APK、MIUI NQNfcNci 的 native 库是否能在 APEX 命名空间加载，都是 v0.4 第一次在真机验证的点。
- **NFC 是高风险系统服务**：刷后若 NFC 崩溃循环，先禁用模块回退，不要反复重启硬扛。
- **账号/TSM 服务端风控**：非 MIUI 环境（属性伪装 + 兼容层）可能仍被风控拒；先用小额卡/新卡验证，别拿唯一主交通卡做首次测试。
- **版权**：提取的小米 APK 仅限你个人学习研究，不要公开分发。