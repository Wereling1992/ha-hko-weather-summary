# HKO Weather Warning Summary

Home Assistant 自定義整合，實時監控香港天文台（HKO）的天氣警告摘要。

- 數據源：<https://rss.weather.gov.hk/rss/WeatherWarningSummaryv2.xml>
- Platform：`sensor`（整合 domain：`hko_weather`）
- 只使用 RSS 的「Name of Warning」欄位

## 功能

- 21 種 HKO 天氣警告類型監控
- 更新頻率：`hourly` / `daily`（預設）/ `manual`
- 實體狀態 `Active` / 未啟用
- 屬性：`active`（bool）、`last_updated`（ISO 時間）

## 安裝

### HACS（推薦）

將本 repo 加入 HACS 自訂整合，搜尋「HKO Weather Warning Summary」安裝，重啟 Home Assistant。

### 手動

```bash
cp -R custom_components/hko_weather ~/.homeassistant/custom_components/
```

重啟 Home Assistant。

### GitHub Actions（可選）

`.github/workflows/update_rss.yml` 每日自動抓取並上傳 warning 摘要 artifact，可作外部監控用途。

## 設定

「設定 → 整合 → 新增整合」→ 搜尋「HKO Weather Warning Summary」→ 選擇更新頻率：

| 選項 | 意義 |
|---|---|
| `hourly` | 每小時更新 |
| `daily` | 每 24 小時更新（預設） |
| `manual` | 只靠手動 `homeassistant.update_entity` |

設定後可在「設定 → 整合」→ 該整合 →「選項」更改頻率。

## 實體

每個警告一個 sensor，entity id 格式 `sensor.hko_weather_warning_<slug>`：

| 分類 | 警告 | Entity id 範例 |
|---|---|---|
| 風球 | Standby #1 | `sensor.hko_weather_warning_standby_1` |
| 風球 | Strong Wind #3 | `sensor.hko_weather_warning_strong_wind_3` |
| 風球 | No.8 NE / NW / SE / SW | `sensor.hko_weather_warning_no_8_ne` … |
| 風球 | No.9 / No.10 | `sensor.hko_weather_warning_no_9` / `_no_10` |
| 暴雨 | Amber / Red / Black Rainstorm | `sensor.hko_weather_warning_amber_rainstorm` … |
| 雷暴 | Thunderstorm | `sensor.hko_weather_warning_thunderstorm` |
| 水浸 | Special Announcement on Flooding in Northern New Territories | `sensor.hko_weather_warning_special_announcement_on_flooding_in_northern_new_territories` |
| 山泥傾瀉 | Landslip Warning | `sensor.hko_weather_warning_landslip_warning` |
| 季風 | Strong Monsoon | `sensor.hko_weather_warning_strong_monsoon` |
| 氣溫 | Frost / Cold / Very Hot | `sensor.hko_weather_warning_frost` … |
| 火險 | Yellow / Red Fire Danger | `sensor.hko_weather_warning_yellow_fire_danger` … |
| 自然災害 | Tsunami | `sensor.hko_weather_warning_tsunami` |

### 狀態

| 狀態 | 意義 |
|---|---|
| `Active` | 該警告現正生效 |
| `null` / unknown | 未生效 |

### 屬性

- `active` — 布林值
- `last_updated` — 最後抓取時間（ISO 8601）

## 自動化範例

```yaml
automation:
  - alias: "HKO 八號風球通知"
    trigger:
      - platform: state
        entity_id: sensor.hko_weather_warning_no_8_ne
        to: "Active"
    action:
      - service: notify.notify
        data:
          message: "天文台已發出八號東北烈風或暴風信號"
```

## 故障排除

```yaml
logger:
  default: info
  logs:
    custom_components.hko_weather: debug
```

- 若實體 unavailable：檢查網絡與 RSS 來源是否可達。
- 若未生效但 RSS 顯示已發出：RSS title 與 21 種關鍵字對不上，需更新 `sensor.py` 的 `WARNING_DEFINITIONS`。

## 更新頻率與 RSS

`manual` 模式下 coordinator 不自動輪詢，可配合：

```yaml
service: homeassistant.update_entity
target:
  entity_id: sensor.hko_weather_warning_no_8_ne
```

## 授權

MIT，見 [LICENSE](LICENSE)。

> 本整合非香港天文台官方產品，警告訊息由香港天文台提供。
