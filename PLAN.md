# PLAN.md: HKO Weather Warning Summary Integration

## Project Root
- Project root: `/Users/ericpoondsi/Downloads/ha-hko-weather-summary`

## Scope
- Data Source: `https://rss.weather.gov.hk/rss/WeatherWarningSummaryv2.xml`
- Domain: `sensor`
- Only: Use 'Name of Warning' field; no other metrics

## Directory Structure
```
ha-hko-weather-summary/
├── custom_components/
│   └── hko_weather/
│       ├── manifest.json
│       ├── __init__.py
│       ├── config_flow.py / config_flow.yaml
│       └── sensor.py
├── .github/workflows/
│   └── update_rss.yml
├── README.md
├── LICENSE (MIT placeholder)
└── ISSUE_TEMPLATE.md
```

## Unique Warnings (21 types)

| Category | Count | Items (friendly names) |
| --- | --- | --- |
| Storm Signal | 8 | Standby #1, Strong Wind #3, No.8 NE, No.8 NW, No.8 SE, No.8 SW, No.9, No.10 |
| Rainstorm | 3 | Amber Rainstorm, Red Rainstorm, Black Rainstorm |
| Thunderstorm | 1 | Thunderstorm |
| Flooding | 1 | Special Announcement on Flooding in Northern New Territories |
| Landslip | 1 | Landslip Warning |
| Monsoon | 1 | Strong Monsoon |
| Temperature | 4 | Frost, Cold, Very Hot |
| Fire | 2 | Yellow Fire Danger, Red Fire Danger |
| Natural Disaster | 1 | Tsunami |
| Subtotal | 21 | Unique warning types |

## Tech Stack
- Python 3.10+
- Component: sensor
- Refresh: daily or manual triggers via HomeAssistant.update_entity

## Data Model (Summary)
- Namespace: `hko_weather`
- Domain: `sensor`
- Entity naming: `sensor.hko_weather_warning_<raw_name_lower>` (optional override)
- Attributes: `last_updated`, `active` (bool)

## Config Flow Options
- Display Mode: "All 21" / "Simple (5 key)" / "Tiered" / "User Custom"
- Update Frequency: `daily` (default) / `hourly` / `manual`
- Naming Strategy: `raw_name` lower + underscores; or use preset naming

## Automation (GitHub Actions)
- Cron (optional): Add to deployments when needed
- Flow: fetch > parse warnings > report via short interval

## Deployment Mode
- Draft: Author mode (HACS style installer script included)
- Can move to Contributor mode with releases/LICENSE if desired

## Deliverables
- `README.md`
- `LICENSE` (MIT placeholder)
- `ISSUE_TEMPLATE.md`
- `config_flow.py / config_flow.yaml`
- `sensor.py`
- `manifest.json`

## Plan Checkpoints
- PLAN.md ready.
- Waiting for repo directory from you.
- We will handoff to Coder after you approve.
