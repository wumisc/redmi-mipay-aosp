# warsaw 组件静态分析（自动生成）

扫描根目录: `staging/module/system`，APK 数量: 5

## `product/app/MINextpay/MINextpay.apk`  (14.5 MB)

- 包名: `com.miui.nextpay`  versionName `26.08.17.4` versionCode `4175`
- minSdk `29` targetSdk `36`
- [androguard 解析失败: 'APK' object has no attribute 'get_attribute']
- dex 总大小: 9.8 MB
- `miui.*` 引用: 124 个，示例: Lmiui/accounts/ExtraAccountManager, Lmiui/cloud/CloudPushConstants, Lmiui/cloud/CloudPushConstants$MICLOUD_PUSH_ATTRI_NAME, Lmiui/cloud/CloudPushConstants$PushType, Lmiui/cloud/CloudPushConstants$WATERMARK_TYPE, Lmiui/cloud/CloudRequestUtils
- `miuix.*` 引用: 1924 个，示例: Lmiuix/androidbasewidget/R$anim, Lmiuix/androidbasewidget/R$animator, Lmiuix/androidbasewidget/R$attr, Lmiuix/androidbasewidget/R$bool, Lmiuix/androidbasewidget/R$color, Lmiuix/androidbasewidget/R$dimen
- `com.miui.*` 引用: 517 个，示例: Lcom/miui/nextpay/App, Lcom/miui/nextpay/hybrid/CustomGsonResponse, Lcom/miui/nextpay/hybrid/HybridActivity, Lcom/miui/nextpay/hybrid/HybridActivity$1, Lcom/miui/nextpay/hybrid/HybridActivity$2, Lcom/miui/nextpay/hybrid/HybridActivity$3
- `com.xiaomi.*` 引用: 785 个，示例: Lcom/xiaomi/accountsdk/account/XiaomiAccount, Lcom/xiaomi/accountsdk/account/XiaomiAccount$a, Lcom/xiaomi/accountsdk/account/data/AccountInfo, Lcom/xiaomi/accountsdk/account/data/AccountInfo$a, Lcom/xiaomi/accountsdk/account/data/ActivatorPhoneInfo, Lcom/xiaomi/accountsdk/account/data/ActivatorPhoneInfo$a
- `com.st.android.nfc_extensions` 引用: 8 个，示例: Lcom/st/android/nfc_extensions/DefaultRouteEntry, Lcom/st/android/nfc_extensions/DefaultRouteEntry$a, Lcom/st/android/nfc_extensions/ServiceEntry, Lcom/st/android/nfc_extensions/ServiceEntry$a, Lcom/st/android/nfc_extensions/StAidGroup, Lcom/st/android/nfc_extensions/StAidGroup$a
- `miui/nfc 权限字符串` 引用: 0 个

## `product/app/MITSMClient/MITSMClient.apk`  (32.8 MB)

- 包名: `com.miui.tsmclient`  versionName `26.10.09.4.f` versionCode `4230`
- minSdk `29` targetSdk `36`
- [androguard 解析失败: 'APK' object has no attribute 'get_attribute']
- dex 总大小: 19.7 MB
- `miui.*` 引用: 2 个，示例: Lmiui/securityspace/CrossUserUtils, Lmiui/util/HapticFeedbackUtil
- `miuix.*` 引用: 2058 个，示例: Lmiuix/androidbasewidget/R$anim, Lmiuix/androidbasewidget/R$animator, Lmiuix/androidbasewidget/R$attr, Lmiuix/androidbasewidget/R$bool, Lmiuix/androidbasewidget/R$color, Lmiuix/androidbasewidget/R$dimen
- `com.miui.*` 引用: 3967 个，示例: Lcom/miui/support/cardview/BackgroundOutline, Lcom/miui/support/cardview/CardView, Lcom/miui/support/cardview/R$array, Lcom/miui/support/cardview/R$attr, Lcom/miui/support/cardview/R$bool, Lcom/miui/support/cardview/R$color
- `com.xiaomi.*` 引用: 1087 个，示例: Lcom/xiaomi/accountsdk/account/XiaomiAccount, Lcom/xiaomi/accountsdk/account/XiaomiAccount$a, Lcom/xiaomi/accountsdk/account/data/AccountInfo, Lcom/xiaomi/accountsdk/account/data/AccountInfo$a, Lcom/xiaomi/accountsdk/account/data/ActivatorPhoneInfo, Lcom/xiaomi/accountsdk/account/data/ActivatorPhoneInfo$a
- `com.st.android.nfc_extensions` 引用: 16 个，示例: Lcom/st/android/nfc_extensions/DefaultRouteEntry, Lcom/st/android/nfc_extensions/DefaultRouteEntry$a, Lcom/st/android/nfc_extensions/ServiceEntry, Lcom/st/android/nfc_extensions/ServiceEntry$a, Lcom/st/android/nfc_extensions/StAidGroup, Lcom/st/android/nfc_extensions/StAidGroup$a
- `miui/nfc 权限字符串` 引用: 12 个，示例: com.miui.nfc.action.RF_ON, com.miui.nfc.action.SET_SWITCH_CARD_LAUNCHABLE_ACTION, com.miui.nfc.action.SIMPLE_CARD_RECORD_EVENT, com.miui.nfc.action.SMART_SELECT_CARD, com.miui.nfc.action.TRANSACTION, com.miui.nfc.action.TRANSACTION_QR

## `product/app/UPTsmService/UPTsmService.apk`  (24.1 MB)

- 包名: `com.unionpay.tsmservice.mi`  versionName `01.00.57` versionCode `57`
- minSdk `19` targetSdk `33`
- [androguard 解析失败: 'APK' object has no attribute 'get_attribute']
- dex 总大小: 3.8 MB
- `miui.*` 引用: 0 个
- `miuix.*` 引用: 0 个
- `com.miui.*` 引用: 58 个，示例: Lcom/miui/tsmclientsdk/BuildConfig, Lcom/miui/tsmclientsdk/IMiTsmResponse, Lcom/miui/tsmclientsdk/IMiTsmResponse$Default, Lcom/miui/tsmclientsdk/IMiTsmResponse$Stub, Lcom/miui/tsmclientsdk/IMiTsmResponse$Stub$Proxy, Lcom/miui/tsmclientsdk/IMiTsmService
- `com.xiaomi.*` 引用: 0 个
- `com.st.android.nfc_extensions` 引用: 0 个
- `miui/nfc 权限字符串` 引用: 0 个

## `product/data-app/MIpay/MIpay.apk`  (115.3 MB)

- 包名: `com.mipay.wallet`  versionName `6.110.0.5679.2731` versionCode `20577679`
- minSdk `23` targetSdk `34`
- [androguard 解析失败: 'APK' object has no attribute 'get_attribute']
- dex 总大小: 38.9 MB
- `miui.*` 引用: 12 个，示例: Lmiui/cloud/finddevice/FindDeviceStatusManager, Lmiui/cloud/finddevice/FindDeviceStatusManagerProvider, Lmiui/process/BuildConfig, Lmiui/process/ForegroundInfo, Lmiui/process/ForegroundInfo$1, Lmiui/process/ForegroundInfoMonitor
- `miuix.*` 引用: 0 个
- `com.miui.*` 引用: 1934 个，示例: Lcom/miui/analytics/ITrack, Lcom/miui/analytics/ITrack$Stub, Lcom/miui/analytics/ITrack$Stub$Proxy, Lcom/miui/privacypolicy/BuildConfig, Lcom/miui/privacypolicy/NetUtils, Lcom/miui/privacypolicy/NetUtils$HttpMethod
- `com.xiaomi.*` 引用: 5409 个，示例: Lcom/xiaomi/account/authenticator/AMPassTokenUpdateUtil, Lcom/xiaomi/account/authenticator/AccountChangedBroadcastHelper, Lcom/xiaomi/account/authenticator/AccountChangedBroadcastHelper$1, Lcom/xiaomi/account/authenticator/AccountChangedBroadcastHelper$UpdateType, Lcom/xiaomi/account/authenticator/ExtraTokensManager, Lcom/xiaomi/account/data/CUserId
- `com.st.android.nfc_extensions` 引用: 0 个
- `miui/nfc 权限字符串` 引用: 0 个

## `product/pangu/system/app/NQNfcNci/NQNfcNci.apk`  (18.1 MB)

- 包名: `com.android.nfc`  versionName `17` versionCode `37`
- minSdk `37` targetSdk `37`
- [androguard 解析失败: 'APK' object has no attribute 'get_attribute']
- dex 总大小: 3.6 MB
- `miui.*` 引用: 3 个，示例: Lmiui/os/Build, Lmiui/util/HapticFeedbackUtil, Lmiui/util/MiuiMultiDisplayTypeInfo
- `miuix.*` 引用: 880 个，示例: Lmiuix/androidbasewidget/R$attr, Lmiuix/androidbasewidget/R$color, Lmiuix/androidbasewidget/R$dimen, Lmiuix/androidbasewidget/R$drawable, Lmiuix/androidbasewidget/R$string, Lmiuix/androidbasewidget/R$style
- `com.miui.*` 引用: 5 个，示例: Lcom/miui/misight/MiEvent, Lcom/miui/misight/MiSight, Lcom/miui/whetstone/IPowerInsightPolicy, Lcom/miui/whetstone/server/IWhetstoneActivityManager, Lcom/miui/whetstone/server/IWhetstoneActivityManager$Stub
- `com.xiaomi.*` 引用: 3 个，示例: Lcom/xiaomi/nfc/IMiNfcAdapter$Stub, Lcom/xiaomi/nfc/MiNfcAdapter, Lcom/xiaomi/nfc/MiNfcAdapter$DiscoveryParams
- `com.st.android.nfc_extensions` 引用: 0 个
- `miui/nfc 权限字符串` 引用: 8 个，示例: com.miui.nfc.action.MITOUCH_ERROR, com.miui.nfc.action.MITOUCH_STATE_CHANGED, com.miui.nfc.action.MITOUCH_TRANSMIT_DONE, com.miui.nfc.action.RF_ON, com.miui.nfc.action.SMART_SELECT_CARD, com.miui.nfc.action.TRANSACTION

