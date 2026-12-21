# v0.4 静态检查与修复记录

检查对象：`redmi-mipay-aosp-poc-v0.4-fullstack-los24-poc.zip`（红米 K90 至尊版 warsaw / LineageOS 24 类原生 / KSU + LSPosed）。

说明：当前只有 Linux 构建环境、没有连接到目标手机，因此本轮全部是静态检查（APK/签名/对齐/依赖/脚本/结构），**没有真机刷入验证**。

## 本轮发现并修复的问题

1. **UPTsmService 漏带运行时库**
   - 问题：此前只复制了 `UPTsmService.apk`，漏掉 stock `product/app/UPTsmService/lib/arm64/` 下的 9 个 so（`libDeepNetV2/libcwlive/libenlic/libentryexpro/libupbio_net/libupliveness/libuptsmaddonmi/libuptsmservice/libxdjacrypto.so`），云闪付交通卡服务会因缺库启动失败。
   - 修复：`prepare-los-v04.py` 复制 9 个 so 到 `module/system/system_ext/app/UPTsmService/lib/arm64/`；`verify-module.py` 检查关键 so 存在。

2. **`miuix.jar` 第二个 dex 被漏合并**
   - 问题：`miuix.jar` 内含 `classes.dex` + `classes2.dex`（822172 B），旧脚本只合并每个 jar 的 `classes.dex`，导致 ~822 KB 的 miuix 类缺失。
   - 修复：合并 `com.xiaomi.nfc.jar`、`miui-framework.jar`、`miuix.jar` 的**全部** `classes*.dex`，最终 `com.xiaomi.nfc.jar` 为 4 dex：`classes.dex`(23140) / `classes2.dex`(7489708) / `classes3.dex`(8568084) / `classes4.dex`(822172)。
   - 同步：README、module/README、PLAN、verify 脚本改为 4-dex 校验。

3. **APEX 目录符号链接导致找不到 NFC APK**
   - 问题：`/apex/<name>` 通常是符号链接，`find` 默认不跟随，可能找不到 APEX 内的 `NfcNci.apk`，导致 APEX 替换分支被跳过。
   - 修复：先 `readlink -f` 解析 APEX 真实路径再 `find`；若 `/system/apex/com.android.nfcservices.*` 存在但 `/apex/com.android.nfcservices` 尚未就绪，最多等 5 秒（10×0.5 s）；lib 目录同时兼容 `lib64` 与 `lib/arm64`。

4. **overlay / bind 符号链接风险**
   - 问题：若 `/system_ext/framework` 等目标是符号链接，直接 `mount --bind`/overlay 会覆盖到链接目标（极端情况下可能误挂整个 `/system/lib64`）；`hide_dir` 隐藏符号链接目录也不可靠。
   - 修复：`overlay_merge` 遇到符号链接目标跳过并写日志；`hide_dir` 先 `readlink -f` 解析真实路径。

5. **APEX lib64 overlay 失败无兜底**
   - 修复：lowerdir-only overlay 失败时，重试带 `upperdir/workdir`（`/data/adb/redmi-mipay-aosp-v04-lib64/{upper,work}`）的 overlay。

6. **service.sh 包安装判断与安装结果记录**
   - 问题：依赖 `pm path` 退出码不可靠；`pm install` 失败也记成成功；`log -t` 写法错误；MuyuMiCloudPerms 直接从只读模块目录安装。
   - 修复：新增 `pkg_installed()` 以 `pm path` 输出非空判断；MuyuMiCloudPerms 先复制到 `/data/local/tmp/muyu-micloudperms.apk` + `chmod 644` 再安装；`pm install -r --force-queryable` 失败记 `WARN`；forceQueryable 判断兼容 `forceQueryable=true` 与 `forceQueryable=false (override=true)`。

7. **MiuiSettings 兜底设备名错误**
   - 修复：`com.xiaomi.account.utils.MiuiSettings` 与 `android.provider.MiuiSettings` 的兜底设备名由 `Xiaomi Pad 7 Pro` 改为 `M332BF`。

8. **脚本可执行位**
   - 修复：`module/customize.sh`、`post-fs-data.sh`、`service.sh` 统一 `chmod 755`，`verify-module.py` 增加可执行位检查。

## 已确认无误的静态项

- 7 个 APK 签名：6 个使用 Lineage nfc 证书（SHA-256 `fae9122a…`，与 `android.uid.nfc` 共享 UID 匹配），UPTsmService 保持中国银联原签（`5f6b3d22…`）。
- 7 个 APK 均通过 `zipalign -c -P 16 4`（16 KB 页对齐）。
- NQNfcNci 的 required uses-library 仅 `com.nxp.nfc.nq`、`com.xiaomi.nfc`，对应 XML/jar 均在；Account/MITSMClient/MINextpay 的 `micloud-sdk` 已提供，MIpay 为非 required。
- 所有 XML 解析通过，`sh -n` 通过；`miui-compat-fix.jar` 与 LSPosed APK 同字节；LSPosed manifest（xposedmodule / description / minversion 82 / 6 个 scope）与 `assets/xposed_init`、compat 类齐全。
- 静态检查修完后 `verify-module.py` 全绿，重新打包后的 zip `unzip -t` 无错，zip 内关键文件（脚本、4 dex jar、LSPosed APK、compat jar）与 `module/` 校验一致。

## 仍需真机验证的风险点（静态无法确认）

- APEX 内 `NfcNci.apk` 文件 bind 替换、`lib64` overlay 在 KernelSU + LineageOS 24 上的实际挂载权限和 SELinux 行为。
- system_server/PMS 对 APEX 内替换后的 nfc 签名 NfcNci 的扫描与加载，以及 NQNfcNci 的 native 库在 APEX linker namespace 中的加载。
- LSPosed 对 6 个作用域的注入，尤其是 `injectCompatClassLoader` 反射修改 `pathList.dexElements` 前插 compat dex 的兼容性。
- TSMClient 的 VAID/设备型号/版本 hook 是否足够通过开户与刷卡流程；云闪付 UPTsmService 的 9 个 so 是否能正常加载。
- 首次开机 Account/Cloud 的 `--force-queryable` 重装路径、`mi_nfc` Binder 注册、NFC 开关/默认钱包设置。