# STATUS.md: HKO Weather Warning Summary

## 專案根目錄
`/Users/ericpoondsi/Downloads/ha-hko-weather-summary`

## 進度

| 階段 | 內容 | 狀態 |
|---|---|---|
| 1 | 專案結構與核心檔案 | ✅ 完成 |
| 2 | Reviewer 審查 → 修復 → PASS | ✅ PASS（2026-12-06 第 3 次重審） |
| 3 | 部署驗證（Home Assistant 實機） | ⏸️ 待開始 |

## 階段 2 PASS 後收尾（2026-12-06）

- 新增 `custom_components/hko_weather/translations/en.json`（HA runtime 實際讀取翻譯檔）。
- `strings.json` / `translations/en.json` 補 `config.abort.single_instance_allowed`。
- `update_rss.yml` 過濾 "There is no warning in force" placeholder，唔計入 total。
- 待用戶：建立 GitHub repo 並 push（`documentation` URL 現時 404）；確認 `@ericpoondsi` 是否正確 codeowner。

## 第 2 次重審修復（2026-12-06）

1. **版本宣告**：`hacs.json` → `homeassistant: 2024.12.0`（`OptionsFlow.config_entry` property 是 2024.12 才加入）。
2. **manifest 必填欄位**：補回 `documentation` / `issue_tracker` / `codeowners: ["@ericpoondsi"]`（真 URL，非 placeholder）；另加 `single_config_entry: true` 防重複設定。
3. **strings.json**：新增，設定／選項表單有英文標籤，唔會顯示 raw key。
4. **workflow**：只掃 `<item><title>`，唔再計入 channel／image title。

## 階段 2 FAIL 修復（2026-12-06）

### 嚴重
1. **補 `hacs.json`**（repo 根目錄）：`name` + `homeassistant: 2024.4.0`（`ConfigFlowResult` 需 2024.4+）。`custom_components/hko_weather/` 已在根目錄。
2. **補 `.github/workflows/update_rss.yml`**：Cron 每日抓 RSS、產生 `warnings.json` artifact。

### 程式碼
3. **重構**：純函數／常數抽去 `custom_components/hko_weather/const.py`（無 HA import，可獨立測試）；`sensor.py`（coordinator + entity）、`config_flow.py`、`__init__.py` 從 `const.py` 引用。
4. **timeout 例外**：`sensor.py` 改 `except (aiohttp.ClientError, asyncio.TimeoutError)`。
5. **死 code**：刪 `CONNECTION_CLASS`；`parse_scan_interval` 只認 `hourly/daily/manual`（未知 fallback daily）；`OptionsFlow.__init__` 移去 class 頂。
6. **manifest.json**：移除 `documentation` / `issue_tracker` / `codeowners` placeholder（`yourusername`），保留 `domain` / `name` / `version` / `config_flow` / `iot_class` / `requirements`。

### 檔案整理
7. `ISSUE_TEMPLATE.md` → `.github/ISSUE_TEMPLATE/bug_report.md` + `feature_request.md`（含 front-matter）。
8. README 第 6 行改為「Platform: `sensor`（整合 domain：`hko_weather`）」。
9. 加 `.gitignore`；刪 `.DS_Store`、`__pycache__`。

### 測試
- 新增 `tests/test_const.py`（stdlib unittest）：
  - `parse_titles`（正常／壞 XML）
  - `is_warning_active`（21 條真實 HKO title 全部命中、無交叉誤配）
  - `select_definitions`（all=21 / simple=5 / custom 過濾 / tiered 排序）
  - `slugify`（Standby #1 → standby_1、No.8 NE → no_8_ne）
  - `parse_scan_interval`（hourly/daily/manual、未知 fallback daily）
- 結果：`python3 -m unittest discover -s tests -v` → **12 tests OK**
- `python3 -m py_compile custom_components/hko_weather/*.py` → 通過

### Git
- 已 `git init` + initial commit（本地，未設 remote）。

## 仍未解決 / 需其他人處理
- **PLAN.md Scope 寫「Domain: sensor」**：正確應為整合 domain `hko_weather`（`sensor` 只是 platform）。依鐵律我唔改 PLAN.md，需 Planner 更新或由用戶拍板。
- **GitHub 發佈**：HACS 只能由公開 GitHub repo 安裝；本機冇 `gh`，remote 及 push 需用戶提供 GitHub 帳號／remote。
- **HA 實機驗證**：未在真實 Home Assistant 運行。

## 執行與安裝
```bash
python3 -m unittest discover -s tests -v
# 手動安裝：
cp -R custom_components/hko_weather ~/.homeassistant/custom_components/
```
HACS：將 GitHub repo 加入 HACS 自訂儲存庫（類別 Integration）→ 搜尋「HKO Weather Warning Summary」。
