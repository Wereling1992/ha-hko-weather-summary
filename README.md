# HKO Weather Warning Summary

A Home Assistant custom integration that monitors the Hong Kong Observatory (HKO) weather warning summary RSS feed and merges it into **11 warning sensors**, plus one diagnostic sensor, all on a single device page.

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![GitHub Release](https://img.shields.io/github/v/release/Wereling1992/ha-hko-weather-summary)](https://github.com/Wereling1992/ha-hko-weather-summary/releases)
[![License](https://img.shields.io/github/license/Wereling1992/ha-mtr-line-status.svg)](LICENSE)

- **Data source:** <https://rss.weather.gov.hk/rss/WeatherWarningSummaryv2.xml>
- **Minimum Home Assistant version:** 2024.12

Documentation is also available in [繁體中文](README.zh-HK.md).

## Features

- **All 11 warnings, always on**: every warning type is exposed as an `enum` sensor with a fixed entity ID.
- **Fixed 60-second polling**: HTTP conditional GET with `ETag` / `Last-Modified`. A `304 Not Modified` response reuses the cached data, so unchanged feeds transfer only a few headers.
- **Priority merging**: when several warnings of the same type are in force, the sensor reports the most severe state.
- **Single device page**: one device, *HKO Weather Warning Summary* (manufacturer: Hong Kong Observatory), lists all 12 entities.
- **Publish-time sensor**: a diagnostic *Last Update* sensor reports the time the HKO feed was last published, taken from the RSS `pubDate` or the HTTP `Last-Modified` header.
- **Lightweight parsing**: sensor states are derived from the RSS "Name of Warning" titles.
- **Brand icons**: `custom_components/hko_weather/brand/icon.png` (256×256) and `icon@2x.png` (512×512) are used automatically on Home Assistant 2026.3+. Older versions fall back to the default puzzle icon.

## Sensors

### Warning sensors (11)

All warning sensors are `device_class: enum` sensors created at setup time; entity IDs are fixed.

| Entity | States (`native_value`) |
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

### Last Update sensor (diagnostic)

| Entity | Details |
|---|---|
| `sensor.hko_weather_last_update` | `device_class: timestamp`, `entity_category: diagnostic` |

The timestamp is resolved in this order:

1. RSS `<channel><pubDate>` → attribute `source: pubDate`
2. HTTP `Last-Modified` response header → attribute `source: last_modified`
3. Neither source available or parseable → `unknown` (a warning is logged)

On a `304 Not Modified` response the timestamp is kept as is, so sensor values stay stable.

### Priority

When multiple warnings of the same category are in force at the same time, the highest priority wins:

| Category | Priority (high → low) |
|---|---|
| Typhoon signal | `no_10` > `no_9` > `no_8_*` (NE/NW/SE/SW) > `strong_wind_3` > `standby_1` |
| Rainstorm | `black` > `red` > `amber` |
| Fire danger | `red` > `yellow` |

## Attributes

Warning sensors:

| Attribute | Meaning |
|---|---|
| `active` | Boolean, `true` whenever `native_value` is not `none` |
| `hko_published` | HKO publish time (ISO 8601); may be `null` |
| `last_fetch_local` | Local time of the last `200 OK` response (ISO 8601); unchanged on `304` |

Last Update sensor:

| Attribute | Meaning |
|---|---|
| `source` | `pubDate`, `last_modified`, or `null` |
| `last_fetch_local` | Local time of the last `200 OK` response |

## Polling

The coordinator polls the HKO RSS feed every **60 seconds** with a conditional request carrying `If-None-Match` (ETag) and `If-Modified-Since` (Last-Modified):

- **`304 Not Modified`**: the cached data is reused and the XML is skipped; `hko_published` and `last_fetch_local` stay unchanged, and sensors remain available.
- **`200 OK`**: warnings, `pubDate`, and validators are re-parsed, and `last_fetch_local` is updated.

Warning changes are reflected within one minute at most.

## Installation

### HACS (recommended)

1. Add this repository to HACS as a **custom repository** with category **Integration**.
2. Search for **HKO Weather Warning Summary** and install it.
3. Restart Home Assistant.

### Manual

Copy the integration folder into your Home Assistant configuration directory:

```bash
cp -R custom_components/hko_weather /path/to/homeassistant/config/custom_components/
```

Then restart Home Assistant.

## Configuration

Go to **Settings → Devices & Services → Add Integration**, search for **HKO Weather Warning Summary**, and confirm. After setup, the 11 warning sensors and the Last Update sensor are created immediately and refresh every 60 seconds. All 12 entities are visible on the device page under **Settings → Devices & Services → HKO Weather Warning Summary**.

## Automation examples

Typhoon signal no. 8 notification:

```yaml
automation:
  - alias: "HKO signal no. 8 notification"
    trigger:
      - platform: state
        entity_id: sensor.hko_weather_typhoon_signal
        to: "no_8_ne"
    action:
      - service: notify.notify
        data:
          message: "The HKO has issued the No. 8 Northeast Gale or Storm signal"
```

Black rainstorm warning notification:

```yaml
automation:
  - alias: "HKO black rainstorm notification"
    trigger:
      - platform: state
        entity_id: sensor.hko_weather_rainstorm
        to: "black"
    action:
      - service: notify.notify
        data:
          message: "The HKO has issued the black rainstorm warning signal"
```

## Troubleshooting

Enable debug logging for the integration:

```yaml
logger:
  default: info
  logs:
    custom_components.hko_weather: debug
```

- **Sensors unavailable**: check that the network can reach the HKO RSS URL.
- **States do not match the feed**: the RSS titles did not match the keyword rules in `const.py`; update `WARNING_SENSORS`.
- **`last_fetch_local` unchanged for a long time**: HKO keeps answering `304 Not Modified`, meaning the warnings have not changed. This is normal.
- **`sensor.hko_weather_last_update` is `unknown`**: the RSS `pubDate` and the HTTP `Last-Modified` header were missing or could not be parsed. Check the logged warning.

## Testing

```bash
python3 -m unittest discover -s tests -v
python3 -m py_compile custom_components/hko_weather/*.py
```

## License

MIT. See [LICENSE](LICENSE).

> This integration is not an official product of the Hong Kong Observatory. Warning information is provided by the Hong Kong Observatory.
