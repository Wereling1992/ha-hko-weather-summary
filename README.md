# HKO Weather Warning Summary

Home Assistant 自定義整合，監控香港天文台（HKO）的天氣警告摘要，並合併成 **11 個 sensor**。

- 數據源：<https://rss.weather.gov.hk/rss/WeatherWarningSummaryv2.xml>
- Platform：`sensor`（整合 domain：`hko_weather`）
- 只使用 RSS 的「Name of Warning」欄位
- 永遠顯示全部 11 個 sensor，冇 display mode、冇 update frequency 設定
- 固定 **每 60 秒** 以 HTTP conditional GET 輪詢（`ETag` / `Last-Modified`）
- 全部 entity 掛在同一個 device 頁面：**HKO Weather Warning Summary**
- 品牌圖示：`custom_components/hko_weather/brand/icon.png`（256×256）同 `icon@2x.png`（512×512）；HA 2026.3+ 會自動使用，舊版本 fallback 預設 puzzle icon
- Repo：<https://github.com/Wereling1992/ha-hko-weather-summary>

## Device 頁面

整合會在 Home Assistant 建立單一 device **HKO Weather Warning Summary**（manufacturer: Hong Kong Observatory），一次過顯示 12 個 entity：

- 11 個 warning sensor（`device_class: enum`）
- 1 個診斷用 **Last Update** sensor（`sensor.hko_weather_last_update`）

在「設定 → 裝置與服務 → HKO Weather Warning Summary」就睇齊全部 sensor。

## 感測器（11 個）

每個 sensor 是 `device_class: enum`，`native_value` 直接係狀態字串。所有 sensor 在設定時一次建立，entity id 固定。

| Entity | 狀態（native_value） |
|---|---|
| `sensor.hko_weather_typhoon_signal` | `none`, `standby_1`, `strong_wind_3`, `no_8_ne`, `no_8_nw`, `no_8_se`, `no_8_sw`, `no_9`, `no_10` |
| `sensor.hko_weather_rainstorm` | `none`, `amber`, `red`, `black` |
| `sensor.hko_weather_fire_danger` | `none`, `yellow`, `red` |
| `sensor.hko_weather_flooding` | `none`, `active` |
| `sensor.hko_weather_thunderstorm` | `none`, `active` |
| `sensor.hko_weather_landslip` | `none`, `active` |
| `sensor.hko_weather_strong_monsoon` | `none`, `active` |
| `sensor.hko_weather_frost` | `none`, `active` |
| `sensor.hko_weather_cold` | `none`, `active` |
| `sensor.hko_weather_very_hot` | `none`, `active` |
| `sensor.hko_weather_tsunami` | `none`, `active` |

另外有 1 個診斷 sensor：

| Entity | 類型 | 數值 |
|---|---|---|
| `sensor.hko_weather_last_update` | `device_class: timestamp`、`entity_category: diagnostic` | HKO RSS 最後發佈／更新時間（timezone-aware） |

同一 device 內，所有 warning sensor 的 `unique_id` 維持 `hko_weather_<category>`，由 v2.0.0 升級 entity id 不變。

## Last Update 時間來源

`native_value` 依以下次序解析，**唔會用本機時間假裝成 HKO 發佈時間**：

1. RSS `<channel><pubDate>`（例：`Wed, 09 Dec 2026 08:00:38 +0800`）→ `source: pubDate`
2. HTTP response 的 `Last-Modified` header → `source: last_modified`
3. 兩者都缺失或解析失敗 → `None`（只 log warning，唔會令 update 失敗）

HKO 回 `304 Not Modified` 時，時間值完全不變，sensor 唔會無故跳動。

## 優先次序

同類多個警告同時生效時，sensor 取最高優先的狀態：

| 類別 | 優先（高 → 低） |
|---|---|
| 風球 | `no_10` > `no_9` > `no_8`（NE/NW/SE/SW） > `strong_wind_3` > `standby_1` |
| 暴雨 | `black` > `red` > `amber` |
| 火險 | `red` > `yellow` |

## 屬性

Warning sensor：

- `active` — 布林值，`native_value != "none"` 即 `true`
- `hko_published` — HKO 發佈時間（ISO 8601），可能係 `null`
- `last_fetch_local` — 最後一次收到 `200 OK` 的本機時間（ISO 8601）；`304` 時不變

Last Update sensor：

- `source` — `pubDate` / `last_modified` / `null`
- `last_fetch_local` — 最後一次收到 `200 OK` 的本機時間

> v2.1.0 起舊 attribute `last_updated` 已改名為 `last_fetch_local`，避免同 HKO 發佈時間混淆。

## 輪詢與快取（Pull，非 Push）

HKO RSS 只支援 HTTP pull，冇 push、webhook 或 WebSocket。本整合的運作方式：

1. coordinator 每 **60 秒** 發一次請求，帶上 `If-None-Match`（ETag）同 `If-Modified-Since`（Last-Modified）。
2. HKO 回 `304 Not Modified` 時，整合沿用快取的舊資料，**不重新解析 XML**，`hko_published` 同 `last_fetch_local` 都不變，sensor 保持 available。
3. HKO 回 `200 OK` 時，重新解析警告、`pubDate` 同 validators，並更新 `last_fetch_local`。

所以警告變動最多 1 分鐘內反映，正常情況（無更新）每次只傳幾個 header，流量極低。

## 安裝

### HACS（推薦）

將 GitHub repo 加入 HACS 自訂儲存庫（類別 Integration）→ 搜尋「HKO Weather Warning Summary」→ 安裝 → 重啟 Home Assistant。

### 手動

```bash
cp -R custom_components/hko_weather ~/.homeassistant/custom_components/
```

重啟 Home Assistant。

## 設定

「設定 → 整合 → 新增整合」→ 搜尋「HKO Weather Warning Summary」→ 按確認即可。冇任何選項要揀；設定後 11 個 warning sensor 加 1 個 Last Update sensor 即時建立，之後每 60 秒自動更新。

## 由 v2.0.0 升級（v2.1.0）

- 新增單一 device 頁面，12 個 entity 集中顯示。
- 新增 `sensor.hko_weather_last_update`。
- 舊 attribute `last_updated` 改名為 `last_fetch_local`，另加 `hko_published`。
- 所有現有 `unique_id` / `entity_id` 不變，唔需要刪除再重新加入；用到舊 attribute 名嘅 template 或自動化要改。

## 由 v1.x 升級（v2.0.0 破壞性改動）

v2.0.0 移除 display mode、update frequency 同 options flow：

- 舊 entry 會自動遷移到 config entry version 3，**唔需要刪除再重新加入**。
- 遷移會清走 `display_mode`、`scan_interval`、`sensors` 舊設定。
- 以前用 `simple` 或 `custom` 只顯示部分 sensor 的用戶，升級後會見到全部 11 個 sensor。
- `unique_id` 維持 `hko_weather_<key>`，現有 entity id 不變。

## 自動化範例

```yaml
automation:
  - alias: "HKO 八號風球通知"
    trigger:
      - platform: state
        entity_id: sensor.hko_weather_typhoon_signal
        to: "no_8_ne"
    action:
      - service: notify.notify
        data:
          message: "天文台已發出八號東北烈風或暴風信號"
```

```yaml
automation:
  - alias: "HKO 黑色暴雨通知"
    trigger:
      - platform: state
        entity_id: sensor.hko_weather_rainstorm
        to: "black"
```

## 故障排除

```yaml
logger:
  default: info
  logs:
    custom_components.hko_weather: debug
```

- 若 sensor unavailable：檢查網絡與 RSS 來源是否可達。
- 若狀態不符：RSS title 與 `const.py` 的關鍵字規則對不上，需更新 `WARNING_SENSORS`。
- 若 `last_fetch_local` 長時間不變：可能 HKO 一直回 `304 Not Modified`，即警告內容冇變，屬正常。
- 若 `sensor.hko_weather_last_update` 係 `unknown`：RSS 冇 `pubDate`、HTTP 又冇 `Last-Modified`，或者時間格式無法解析，睇 log 的 warning。

## 測試

```bash
python3 -m unittest discover -s tests -v
python3 -m py_compile custom_components/hko_weather/*.py
```

## 授權

MIT，見 [LICENSE](LICENSE)。

> 本整合非香港天文台官方產品，警告訊息由香港天文台提供。
