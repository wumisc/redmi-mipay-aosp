# 第三方来源与许可声明（v0.6 Athens 致敬版）

本项目 v0.6 的「AOSP NFC 保留 + NfcCompat(mi_nfc) + CN TSM 补丁」设计学习并改编自
**Athens** 项目（作者 YuanHuakk 及其贡献者）：

- 仓库：https://github.com/YuanHuakk/athens_manifest
- 设备树/兼容层参考：`device/xiaomi/athens/nfc/`（`prepare_tsm.py`、`compat/src/org/lineageos/athens/nfc/NfcCompatApplication.java`、`compat/src/com/xiaomi/nfc/IMiNfcAdapter.aidl`、`cta` / `account-compat`）
- 许可：Apache License 2.0（许可证全文见 `LICENSES/Apache-2.0.txt`，同时保留上游 `NOTICE.md` 的来源说明）

本仓库中直接改编自 Athens 或与其同源的文件：

| 文件 | 说明 |
|---|---|
| `compat/nfc-compat/src/io/github/wumisc/minfc/NfcCompatApplication.java` | 由 Athens `NfcCompatApplication` 改编：注册 `mi_nfc`，适配 `getSeRouting`/`getFeatureVersion`/`activateSeInterface`/`deactivateSeInterface`/`stopPoll`/`startPoll` 轮询租约与 eSE 清理逻辑；增加 `addService` try/catch 与日志标签 |
| `compat/nfc-compat/src/com/xiaomi/nfc/IMiNfcAdapter.aidl` | 依据 Athens AIDL 与国行 `com.xiaomi.nfc.jar` 的 29 方法接口事务号对齐后的精简 7 方法子集（事务号 1/10/11/22/23/24/25） |
| `tools/patch-tsm-athens.py` | 由 Athens `device/xiaomi/athens/nfc/prepare_tsm.py` 改编并适配国行 MITSMClient 26.12.15.403.f：`knownCerts` + `protectionLevel` 补丁、`TSMFeatureProvider.call` 放行原签 `com.mipay.wallet` |
| `tools/prepare-los-v06.py` | 采用 Athens 非 stock NFC 路线（保留 AOSP NfcNciApex / `com.android.nfc`；`com.nxp.nfc.nq` 库名指向现代 NXP 实现；不再替换 APEX 或注入 NQNfcNci） |
| `compat/cta-proxy/` | CTA 声明代理返回 `RESULT_FIRST_USER(1)`，语义对齐 Athens `TsmConsentActivity`（附带本仓库原 proxy 适配） |

上游 Athens 的版权归其作者所有；本仓库仅对上述改编文件及配套脚本保留 Apache-2.0 许可与署名。
小米/银联 APK、原厂框架 JAR 与 ROM 资产版权归各自权利人，仅用于个人学习研究，不在本仓库再分发 APK 到 GitHub。
