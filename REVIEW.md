# REVIEW.md — HKO Weather Warning Summary

- 審查日期：2026-12-06（第 3 次重審）
- 審查階段：階段 2 — HACS 安裝阻塞修復驗證（最終）
- 依據：`PLAN.md`、`STATUS.md`、實際檔案、`git log`、HACS／Home Assistant 官方 schema 與 source
- 審查員：Reviewer（獨立審查，未改任何 code）

## 結論：PASS

上兩次嘅阻塞全部解決：`hacs.json` 存在且有效、最低版本同代碼實際需求一致（2024.12.0）、`manifest.json` 三個 HACS 必填欄已補真值。代碼層面冇發現會阻安裝或令功能失效嘅問題。可以交用戶驗收（實際安裝仍要 repo 上 GitHub，見下）。

## 已核實通過

### 安裝層
- `hacs.json`：JSON 有效，`name` 必填欄有，`homeassistant: "2024.12.0"`
- 版本一致性：`OptionsFlow.config_entry` 係 HA 2024.12.0 才加入 `OptionsFlow`（我對照過 2024.4.0／2024.11.0／2024.12.0 的 `config_entries.py`），宣告 2024.12.0 正確
- `manifest.json`：`documentation`、`issue_tracker`、`codeowners` 已補；符合 HACS `INTEGRATION_MANIFEST_JSON_SCHEMA`（codeowners／documentation／issue_tracker／domain／name／version 全 Required）
- `single_config_entry: true` 已加，可防止重複 entry 撞 unique_id
- `.github/workflows/update_rss.yml`：`root.iter("item")` + `findtext("title")`，唔再計 channel／image title；YAML 解析通過

### 代碼層
- `python3 -m py_compile custom_components/hko_weather/*.py` → 通過
- `python3 -m unittest discover -s tests -v` → **12 tests OK**
- `const.py` 無 Home Assistant import；`sensor.py` timeout 捕捉 `(aiohttp.ClientError, asyncio.TimeoutError)`
- Config／options flow 全部 `vol.In()` 驗證；`display_mode`、`scan_interval`、`warnings` 有 `strings.json` 條目
- `hacs.json`、`manifest.json`、`strings.json` 三個 JSON 全部有效
- 安全：無硬編碼密碼／token／API key；RSS 公開 HTTPS；無注入面

## 建議優化（非阻塞，可下個迭代）

### 1. `strings.json` 對 custom integration 喺 runtime 唔會生效

- 位置：`custom_components/hko_weather/strings.json`
- 查證：HA `helpers/translation.py`（2024.12.0）只讀 `integration.file_path / "translations" / <lang>.json`；`strings.json` 係 core 嘅翻譯來源／hassfest 用，custom component 唔會載入。
- 影響：實機「新增整合／選項」表單仍然會顯示 `display_mode`、`scan_interval` 呢啲 raw key，`{rss_url}`／`{modes}` 描述亦唔會出現。功能正常，只係 UI 難睇。
- 修改方向：複製一份做 `custom_components/hko_weather/translations/en.json`（內容同 strings.json 一樣即可），再視需要加 `zh-Hant.json`。

### 2. 缺 `abort.single_instance_allowed` 字串

- 位置：`strings.json` `config.abort` 只有 `already_configured`
- 問題：`single_config_entry: true` 觸發嘅 abort reason 係 `single_instance_allowed`，冇字串會顯示 raw key。
- 修改方向：`config.abort.single_instance_allowed` 加一句「只可以設定一次。」（同時加落 `translations/en.json`）。

### 3. `documentation`／`issue_tracker` 網址現時 404、`codeowners` 係推斷

- 核實：`https://github.com/ericpoondsi` → 200（帳號存在）；`https://github.com/ericpoondsi/ha-hko-weather-summary` → **404（repo 未建立）**
- 影響：現階段 HACS 由呢個 URL 根本裝唔到（repo 未 push）；文件／issue 連結亦會 404。
- 需用戶確認：GitHub 帳號係咪 `ericpoondsi`；如果唔係，`manifest.json` 三個值要換。

### 4. workflow 產出仍包含「無警告」字句

- `warnings.json` 會包含 `There is no warning in force (...)` 作為一條「warning」。
- 影響：artifact 的 `total` 會顯示 1，即使實際無警告。
- 修改方向：過濾 `no warning in force` 字句（或另加 `active` 欄）。

## 仍未驗（環境所限）

- 真實 HA 實機：RSS 抓取、21 個 entity 建立、options flow reload、manual 模式 `update_entity`
- 真實「有警告生效」的 RSS 配對（現時 feed 只有 `There is no warning in force`）
- HACS 實際加入（要 repo 先上 GitHub）

## 下一步（用戶）

1. 將 repo push 上公開 GitHub（remote 未設），HACS 才裝得到。
2. 確認 GitHub 帳號係 `ericpoondsi`，否則叫 Coder 改 `manifest.json` 三個值。
3. 建議 Coder 補 `translations/en.json`（同 `single_instance_allowed` 字串），下次一齊交。
4. HA 2024.12 或之後先支援；舊版會裝唔到（HACS 會擋）。
