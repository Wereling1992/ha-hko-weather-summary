# STATUS.md: HKO Weather Warning Summary

## 專案根目錄
`/Users/ericpoondsi/Downloads/ha-hko-weather-summary`

## 進度

| 階段 | 內容 | 狀態 |
|---|---|---|
| 1 | 專案結構與核心檔案 | ✅ 完成 |
| 2 | Reviewer 審查（REVIEW.md） | ⏳ 待審 |
| 3 | 部署驗證（Home Assistant 實機） | ⏸️ 待開始 |

## 第 1 步完成內容

### 檔案
- `custom_components/hko_weather/manifest.json` — domain `hko_weather`、`config_flow: true`、`iot_class: cloud_polling`
- `custom_components/hko_weather/__init__.py` — coordinator 建立、sensor platform forward、options 更新自動 reload
- `custom_components/hko_weather/sensor.py` — RSS fetch/parse、21 種 warning、entity 命名對齊 README
- `custom_components/hko_weather/config_flow.py` — Display Mode（`all` / `simple` / `tiered` / `custom`）＋更新頻率（`hourly` / `daily` / `manual`）驗證，custom mode 多選 21 種，options flow 同樣支援
- `README.md`、`LICENSE`（MIT）、`ISSUE_TEMPLATE.md`
- `.github/workflows/update_rss.yml` — Cron 每日抓取

### 命名對齊（README 21 種）
Entity id 由 `hko_weather_warning_<slug>` 產生，例如：
- `sensor.hko_weather_warning_standby_1`
- `sensor.hko_weather_warning_strong_wind_3`
- `sensor.hko_weather_warning_no_8_ne`
- `sensor.hko_weather_warning_amber_rainstorm`
- `sensor.hko_weather_warning_black_rainstorm`
- `sensor.hko_weather_warning_thunderstorm`

### Loop 修正（對應 REVIEW.md）
- `config_flow.py`：移除未使用 `META_SCHEMA`／`STEP_SERVICE_DATA_SCHEMA`；`scan_interval` 以 `vol.In(["hourly","daily","manual"])` 驗證，存 entry data/options，`__init__` 讀取後轉 `timedelta` 交 coordinator（`manual` = `update_interval=None`）。
- Display Mode（PLAN 要求）：`all`（21 種）／`simple`（5 個關鍵：No.8 NE/NW/SE/SW + Black Rainstorm）／`tiered`（按風球→暴雨排序）／`custom`（多選 21 種）。於 config flow 及 options flow 實作。
- `__init__.py`：改為建 `HkoWeatherCoordinator`、`async_forward_entry_setups`、`async_unload_platforms`，不再手動 set `hass.data` 硬編碼 name。
- `sensor.py`：`_attr_suggested_object_id` / `unique_id` 用 `slugify()` 對齊 README 命名。

### 執行與測試
```bash
# 語法檢查
python3 -m py_compile custom_components/hko_weather/*.py
```
實機安裝：複製 `custom_components/hko_weather` 到 Home Assistant 的 `custom_components/`，重啟，於「設定 → 整合 → 新增整合」搜尋「HKO Weather Warning Summary」。

## 待驗證
- 未在真實 Home Assistant 環境運行（無 HA 實機），功能驗證留待階段 3。
