<img src="custom_components/hko_weather/brand/icon@2x.png" width="128" alt="HKO Weather Warning Summary icon">

# HKO Weather Warning Summary

Home Assistant 自定義整合，監控香港天文台（HKO）天氣警告摘要 RSS，並合併成 **11 個警告 sensor**，另加 1 個診斷 sensor，全部集中喺同一個 device 頁面。

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![GitHub Release](https://img.shields.io/github/v/release/Wereling1992/ha-hko-weather-summary)](https://github.com/Wereling1992/ha-hko-weather-summary/releases)
[![License](https://img.shields.io/github/license/Wereling1992/ha-hko-weather-summary.svg)](LICENSE)

- **數據源**：<https://rss.weather.gov.hk/rss/WeatherWarningSummaryv2.xml>
- **最低 Home Assistant 版本**：2024.12

English documentation: [README.md](README.md).

## 功能

- **11 個警告全日顯示**：每種警告都係一個 `enum` sensor，entity ID 固定。
- **每 60 秒更新**：每 60 秒檢查一次數據源，新警告正常情況下最遲一分鐘內反映。
- **單一 device 頁面**：一個 device *HKO Weather Warning Summary*（manufacturer: Hong Kong Observatory）列出全部 12 個 entity。
- **發佈時間 sensor**：診斷用 *Last Update* sensor 顯示 HKO 數據最後發佈時間，取自 RSS `pubDate` 或 HTTP `Last-Modified` header。

## 安裝

### HACS（推薦）

1. 開 **HACS** → **Integrations**
2. 撳右上面三點（⋮）→ **Custom repositories**
3. 加入以下 repo，類別揀 **Integration**：
   ```
   https://github.com/Wereling1992/ha-hko-weather-summary
   ```
4. 搜尋 **HKO Weather Warning Summary** 下載
5. 重啟 Home Assistant
6. 去 **設定 → 裝置與服務 → 新增整合** 搜尋 **HKO Weather Warning Summary**

### 手動安裝

1. 下載最新 [Release](https://github.com/Wereling1992/ha-hko-weather-summary/releases)
2. 將 `custom_components/hko_weather` 資料夾複製到 Home Assistant 嘅 `config/custom_components/` 目錄
3. 重啟 Home Assistant
4. 喺 UI 加入整合

## 設定

去 **設定 → 裝置與服務 → 新增整合**，搜尋 **HKO Weather Warning Summary** 並確認。設定後 11 個警告 sensor 同 Last Update sensor 即時建立，之後每 60 秒自動更新。全部 12 個 entity 都顯示喺 device 頁面（**設定 → 裝置與服務 → HKO Weather Warning Summary**）。

## 感測器

### 警告 sensor（11 個）

全部警告 sensor 都係 `device_class: enum` sensor，設定時一次建立，entity ID 固定並帶 device name 前綴（`sensor.hko_weather_warning_summary_…`）。

| Entity | 狀態（`native_value`） |
|---|---|
| `sensor.hko_weather_warning_summary_typhoon_signal` | `none`, `standby_1`, `strong_wind_3`, `no_8_ne`, `no_8_nw`, `no_8_se`, `no_8_sw`, `no_9`, `no_10` |
| `sensor.hko_weather_warning_summary_rainstorm` | `none`, `amber`, `red`, `black` |
| `sensor.hko_weather_warning_summary_fire_danger` | `none`, `yellow`, `red` |
| `sensor.hko_weather_warning_summary_flooding_in_northern_new_territories` | `none`, `active` |
| `sensor.hko_weather_warning_summary_thunderstorm` | `none`, `active` |
| `sensor.hko_weather_warning_summary_landslip` | `none`, `active` |
| `sensor.hko_weather_warning_summary_strong_monsoon` | `none`, `active` |
| `sensor.hko_weather_warning_summary_frost` | `none`, `active` |
| `sensor.hko_weather_warning_summary_cold` | `none`, `active` |
| `sensor.hko_weather_warning_summary_very_hot` | `none`, `active` |
| `sensor.hko_weather_warning_summary_tsunami` | `none`, `active` |

### Last Update sensor（診斷）

| Entity | 詳情 |
|---|---|
| `sensor.hko_weather_warning_summary_last_update` | `device_class: timestamp`、`entity_category: diagnostic` |

時間依以下次序解析：

1. RSS `<channel><pubDate>` → attribute `source: pubDate`
2. HTTP `Last-Modified` response header → attribute `source: last_modified`
3. 兩者都缺失或無法解析 → `unknown`（會 log warning）

收到 `304 Not Modified` 時時間值保持不變，sensor 狀態穩定。

## 屬性

警告 sensor：

| 屬性 | 意思 |
|---|---|
| `active` | 布林值，`native_value` 唔係 `none` 即 `true` |
| `hko_published` | HKO 發佈時間（ISO 8601）；可能係 `null` |
| `last_fetch_local` | 最後一次收到 `200 OK` 嘅本機時間（ISO 8601）；`304` 時不變 |

Last Update sensor：

| 屬性 | 意思 |
|---|---|
| `source` | `pubDate`、`last_modified` 或 `null` |
| `last_fetch_local` | 最後一次收到 `200 OK` 嘅本機時間 |

## 輪詢

Coordinator 每 **60 秒** 向 HKO RSS 發一次 conditional request，帶上 `If-None-Match`（ETag）同 `If-Modified-Since`（Last-Modified）：

- **`304 Not Modified`**：沿用快取資料，唔會重新解析 XML；`hko_published` 同 `last_fetch_local` 不變，sensor 保持 available。
- **`200 OK`**：重新解析警告、`pubDate` 同 validators，並更新 `last_fetch_local`。
- **防 stale validator**：連續 2 次收到 `304` 後，下一次輪詢會唔帶 conditional headers，確保快取警告最壞 3 分鐘內刷新一次。

正常情況下，警告變動最遲一分鐘內反映；只有防 stale-validator 防禦觸發時（連續 2 次收到 `304` 後），變動最壞要等 3 分鐘先反映。

## 自動化範例

八號風球通知：

```yaml
automation:
  - alias: "HKO 八號風球通知"
    trigger:
      - platform: state
        entity_id: sensor.hko_weather_warning_summary_typhoon_signal
        to: "no_8_ne"
    action:
      - service: notify.notify
        data:
          message: "天文台已發出八號東北烈風或暴風信號"
```

黑色暴雨警告通知：

```yaml
automation:
  - alias: "HKO 黑色暴雨通知"
    trigger:
      - platform: state
        entity_id: sensor.hko_weather_warning_summary_rainstorm
        to: "black"
    action:
      - service: notify.notify
        data:
          message: "天文台已發出黑色暴雨警告信號"
```

## 故障排除

- **Sensor unavailable**：檢查網絡係咪連得到 HKO RSS URL。
- **狀態同數據源唔符**：HKO 有新或特別嘅警告標題未被識別，請開 issue 等我更新關鍵字規則。
- **`last_fetch_local` 長時間不變**：HKO 一直回 `304 Not Modified`，即警告內容冇變，屬正常。
- **`sensor.hko_weather_warning_summary_last_update` 係 `unknown`**：RSS 冇 `pubDate`、HTTP 又冇 `Last-Modified`，或者時間格式無法解析，睇 log 嘅 warning。

啟用整合 debug logging：

```yaml
logger:
  default: info
  logs:
    custom_components.hko_weather: debug
```

## 授權

MIT，見 [LICENSE](LICENSE)。

> 本整合非香港天文台官方產品，警告訊息由香港天文台提供。
