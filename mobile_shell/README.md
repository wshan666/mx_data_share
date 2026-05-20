# ChipMonitor iOS Shell

杩欎釜鐩綍鏄幇鏈夌鐮佺洃鎺х湅鏉跨殑 iOS 澶栧３宸ョ▼銆?

## 璁捐鍘熷垯

- 淇濈暀褰撳墠缃戦〉鐪嬫澘锛屼笉鏇挎崲鐜版湁 `index.html`
- iOS 绔紭鍏堜綔涓鸿繙绔湅鏉垮鍣紝鐩存帴鍔犺浇閮ㄧ讲濂界殑椤甸潰
- 浠撳簱閲屼繚鐣?Capacitor 宸ョ▼銆乮OS 鍘熺敓宸ョ▼鍜?GitHub Actions 鏋勫缓娴佺▼

## 鏈湴鍛戒护

```bash
npm ci
npm run cap:sync:ios
npm run open:ios
```

## 鍏抽敭鐜鍙橀噺

- `APP_REMOTE_URL`: iOS 澹冲姞杞界殑杩滅鐪嬫澘鍦板潃

褰撳墠榛樿鍦板潃锛?
- `https://YOUR_DOMAIN.example.com/panel.html#overview`

## GitHub Actions 闇€瑕佺殑 Secrets

- `APP_REMOTE_URL`
- `APPLE_TEAM_ID`
- `IOS_P12_BASE64`
- `IOS_P12_PASSWORD`
- `IOS_PROFILE_BASE64`
- `ALIYUN_HOST`
- `ALIYUN_PORT`
- `ALIYUN_USER`
- `ALIYUN_PASSWORD`
- `ALIYUN_PATH`

## 鍙戝竷閾捐矾

1. GitHub Actions 鍦?macOS runner 涓婃墽琛?
2. 鐢?`APP_REMOTE_URL` 瑕嗙洊 Capacitor 杩滅鍦板潃
3. 鏋勫缓 `ipa`
4. 涓婁紶 Actions Artifact
5. 鑷姩鍚屾鍒伴樋閲屼簯娴嬭瘯鏈嶅姟鍣?

## 宸ヤ綔娴佽鏄?

- `ios-shell-build.yml`: 鏈夌鍚嶆瀯寤猴紝閫傚悎宸茬粡鍑嗗濂?Apple 璇佷功鍜屾弿杩版枃浠舵椂浣跨敤
- `ios-shell-build-unsigned.yml`: 鏃犵鍚嶆瀯寤猴紝浜у嚭鍙户缁氦缁欑涓夋柟绛惧悕骞冲彴澶勭悊鐨?`ipa`


