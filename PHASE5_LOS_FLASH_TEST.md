# Phase 5 · warsaw LineageOS 24 刷入与小米智能卡 PoC 验证手册

> 对应整包：`warsaw-v2-20261215-flashable.zip`（4,205,857,268 B）
> 整包 SHA-256：`b71cf88a3717f24a001eaaf9ae7aa9ad129c495c736abeb70ded4c1c857f8487`
> 当前模块：`dist/redmi-mipay-aosp-poc-v0.4-fullstack-los24-poc.zip`（**完整刷入/验证步骤改看 `PHASE6_V04_FULLSTACK.md`**）
> 历史模块：`dist/redmi-mipay-aosp-poc-v0.3-los24-poc.zip`（SHA-256 `b554db26a91d4628ba22613a8e9be65fa8e5d12ff47f9a8a404a33dadb593e02`，已被 v0.4 取代）

## 1. 取包（当前唯一卡点）

酷安帖子（`https://www.coolapk.com/feed/75619617`）里作者给的三个入口：

| 网盘 | 链接 | 当前状态 |
|---|---|---|
| 夸克 | `https://pan.quark.cn/s/047c5288e573?pwd=6tXF` | 网页/API 普通账号下载大文件返回 `23018 download file size limit`；转存提示容量不足 |
| 百度 | `https://pan.baidu.com/s/1Nji29K9Bv4yFafEnK8ybNQ?pwd=t4dz` | 需要登录/客户端 |
| 123 云盘 | `https://1824997918.share.123pan.cn/123pan/aJ22jv-1JBKh?pwd=GI2f#` | 网页“浏览器下载”要求扫码开通下载套餐（¥2 仅本次 / ¥4.99 连续包月） |

**建议路径**：用手机上的夸克 App / 百度网盘 App / 123 云盘客户端打开分享链接，先把 `warsaw-v2-20261215-flashable.zip` 下载到本地，再传到电脑（或直接传回本工作区）。**不要**在网页上点浏览器下载来绕付费墙。

下载后在目录内校验：

```bash
sha256sum warsaw-v2-20261215-flashable.zip
# 期望：b71cf88a3717f24a001eaaf9ae7aa9ad129c495c736abeb70ded4c1c857f8487
```

## 2. 刷前准备

1. Bootloader 已解锁；电量 ≥ 60%；数据线直插主板后置 USB，不用 hub。
2. **备份会丢的数据**：解锁/刷机都会清空 data。确认原厂 eSE 里的公交卡/门卡能在小米钱包里查到（卡数据本身在 eSE，不会因刷 ROM 丢失，但不要做清 eSE/格式化安全区操作）。
3. 准备 `platform-tools`（Linux/macOS 用 `sudo` 执行 fastboot），解压 `warsaw-v2-20261215-flashable.zip`。
4. 解压后先跑包内校验：

```bash
cd warsaw-v2-20261215-flashable
sha256sum -c SHA256SUMS.txt
```

## 3. 刷入 LineageOS 24（bootloader fastboot）

关机后按 **音量下 + 电源** 进 fastboot。以下顺序按帖子与包内 `FLASHING.md`：

```bash
fastboot flash boot        boot.img
fastboot flash init_boot   init_boot.img
fastboot flash vendor_boot vendor_boot.img
fastboot flash dtbo        dtbo.img
fastboot flash pvmfw       pvmfw.img
fastboot flash vbmeta      vbmeta.img
fastboot flash vbmeta_system vbmeta_system.img
fastboot flash super       super.img

fastboot format userdata
fastboot format metadata
fastboot reboot
```

注意：

- `vbmeta` **裸刷**，不要加 `--disable-verity` / `--disable-verification` 之类 flag。
- `format userdata` / `format metadata` 必须是 `format`，不是 `erase`。
- 首次开机约 2–3 分钟。若反复启动失败后 fastboot 报 `Load Error`，先 `fastboot set_active a` 再试；中途打断可长按电源 15 秒重启。
- 本机不能进 fastbootd，全部在 bootloader fastboot 操作。

## 4. 进系统后的基线检查

打开开发者选项 + USB 调试，连电脑：

```bash
adb shell getprop ro.lineage.version
# 期望含：24.0-20261211-UNOFFICIAL-warsaw 或 24.0 版本号

adb shell pm path com.android.nfc
adb shell pm path com.miui.tsmclient || true
adb shell getprop ro.hardware.nfc
adb shell getprop ro.vendor.se.type
adb shell service list | grep -iE 'nfc|secure_element|nxp'
```

基线记录：此时 `com.android.nfc` 应在 LOS 自带路径（预期 `/system/priv-app/NfcNci/NfcNci.apk` 或 `/product/...`）；小米钱包组件尚未安装属正常。

## 5. Root 环境

- LOS v2 内核已内置 **KernelSU Next v3.4.2**；安装对应 Version 的 KernelSU Next Manager APK，确认 `adb shell su -c id` 返回 uid=0。
- 准备 LSPosed（Zygisk 方案，如 Zygisk Next + LSPosed）。v0.4 全栈模块依赖 LSPosed 兼容层（`io.github.wumisc.xiaomiport`），刷模块后按 `PHASE6_V04_FULLSTACK.md` §3 启用并勾选 6 个作用域。

## 6. 安装 v0.4 测试模块并采集日志

把模块 zip 推到手机，用 KernelSU Manager 的“安装模块”刷入并重启；或：

```bash
adb push dist/redmi-mipay-aosp-poc-v0.4-fullstack-los24-poc.zip /sdcard/
# 打开 KernelSU Manager → 模块 → 从本地安装 → 选择 zip → 重启
```

**v0.4 首次开机还需要在 LSPosed 管理器启用模块并勾选 6 个作用域再重启一次；完整步骤、检查命令和故障速查以 `PHASE6_V04_FULLSTACK.md` 为准。** 本节以下内容仅保留 LOS 侧的通用采集命令。

重启后确认模块已挂载：

```bash
adb shell su -c 'ls -l /data/adb/modules/redmi-mipay-aosp-poc'
adb shell pm path com.android.nfc
adb shell dumpsys package com.android.nfc | grep -E 'userId|sharedUser|signatures|codePath'
```

**关键预期**：`pm path com.android.nfc` 应指向 `/system_ext/priv-app/NQNfcNci/NQNfcNci.apk`。若仍指向 LOS 自带 `NfcNci`，先查模块是否启用、路径替换是否生效，不要继续做刷卡测试。

采集脚本（本仓库 `tools/collect-los-nfc-logs.sh`）：

```bash
adb push tools/collect-los-nfc-logs.sh /data/local/tmp/
adb shell su -c 'sh /data/local/tmp/collect-los-nfc-logs.sh' > los-nfc-logs.txt 2>&1
```

重点看：

- `pm path` / `codePath` 是否指向模块里的 `NQNfcNci`；
- `NoClassDefFoundError` / `ClassNotFoundException`（`miui.*`、`miuix.*`、`com.miui.*`）是否消失；
- `avc: denied` 是否涉及 `nfc`、`ese`、`tee`、`nxp`；
- `service list` 中 NXP AIDL HAL、`ISecureElement/eSE1` 是否在线。

## 7. 功能验证顺序

1. 打开 NFC 开关，`logcat` 观察 `NfcService` 是否常驻、无崩溃。
2. 打开小米钱包/MITSMClient，登录小米账号；看卡片列表是否加载。
3. 先对一张**余额小王新卡**做开卡/充值（别拿唯一主交通卡直接试）。
4. 闸机贴刷验证；记录成功/失败截图 + `logcat -b all`。
5. 门禁卡模拟另测（eSE applet 写入）；银行人脸/微信支付不在本轮 PoC 范围。

## 8. 失败回退

模块为 systemless：在 KernelSU Manager 中禁用 `redmi-mipay-aosp-poc` 模块并重启即可恢复 LOS 默认 NFC。若 NFC 服务崩溃导致无法进系统，可 `adb shell su -c 'touch /data/adb/modules/redmi-mipay-aosp-poc/disable'` 后重启。整机回退 HyperOS 则需另用国行 fastboot 包（刷前务必备份）。

## 9. 需要回传给我分析的文件

- `los-nfc-logs.txt`
- 刷入 v0.3 重启后的 `adb shell pm path com.android.nfc` 输出
- 小米钱包界面截图 + 崩溃时 `logcat -b all` 尾部 300 行
- `adb shell dumpsys package com.miui.tsmclient`（若已安装）