"""Constants and pure helpers for HKO Weather Warning Summary.

Eleven merged sensors per PLAN.md. This module has no Home Assistant
imports so it can be unit tested without a running Home Assistant.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import timedelta

DOMAIN = "hko_weather"
HKO_RSS_URL = "https://rss.weather.gov.hk/rss/WeatherWarningSummaryv2.xml"

# Update-frequency presets (PLAN: daily default / hourly / manual).
SCAN_INTERVAL_OPTIONS: dict[str, timedelta | None] = {
    "hourly": timedelta(hours=1),
    "daily": timedelta(hours=24),
    "manual": None,
}
DEFAULT_SCAN_INTERVAL = "daily"

# Display modes (PLAN section 3).
DISPLAY_MODES: dict[str, str] = {
    "all": "All 11",
    "simple": "Simple (3 key)",
    "tiered": "Tiered",
    "custom": "User Custom",
}
DEFAULT_DISPLAY_MODE = "all"

# Keys used by Simple mode.
SIMPLE_KEYS: tuple[str, ...] = ("typhoon_signal", "rainstorm", "fire_danger")

# Tier order (also the definition order below).
TIER_ORDER: tuple[str, ...] = (
    "typhoon_signal",
    "rainstorm",
    "fire_danger",
    "flooding",
    "thunderstorm",
    "landslip",
    "strong_monsoon",
    "frost",
    "cold",
    "very_hot",
    "tsunami",
)

NONE = "none"
ACTIVE = "active"


@dataclass(frozen=True)
class StateRule:
    """A rule that maps RSS titles to one state value."""

    state: str
    keywords: tuple[str, ...]


@dataclass(frozen=True)
class SensorDefinition:
    """Definition of one merged warning sensor."""

    key: str
    name: str
    states: tuple[str, ...]
    priority: tuple[str, ...]
    rules: tuple[StateRule, ...]
    icon: str = "mdi:weather-alert"


WARNING_SENSORS: tuple[SensorDefinition, ...] = (
    SensorDefinition(
        key="typhoon_signal",
        name="Typhoon Signal",
        states=(
            NONE,
            "standby_1",
            "strong_wind_3",
            "no_8_ne",
            "no_8_nw",
            "no_8_se",
            "no_8_sw",
            "no_9",
            "no_10",
        ),
        priority=(
            "no_10",
            "no_9",
            "no_8_ne",
            "no_8_nw",
            "no_8_se",
            "no_8_sw",
            "strong_wind_3",
            "standby_1",
        ),
        rules=(
            StateRule("standby_1", ("standby",)),
            StateRule("strong_wind_3", ("strong wind",)),
            StateRule("no_8_ne", ("no. 8", "northeast")),
            StateRule("no_8_nw", ("no. 8", "northwest")),
            StateRule("no_8_se", ("no. 8", "southeast")),
            StateRule("no_8_sw", ("no. 8", "southwest")),
            StateRule("no_9", ("no. 9",)),
            StateRule("no_10", ("no. 10",)),
        ),
        icon="mdi:weather-hurricane",
    ),
    SensorDefinition(
        key="rainstorm",
        name="Rainstorm",
        states=(NONE, "amber", "red", "black"),
        priority=("black", "red", "amber"),
        rules=(
            StateRule("amber", ("amber", "rainstorm")),
            StateRule("red", ("red", "rainstorm")),
            StateRule("black", ("black", "rainstorm")),
        ),
        icon="mdi:weather-pouring",
    ),
    SensorDefinition(
        key="fire_danger",
        name="Fire Danger",
        states=(NONE, "yellow", "red"),
        priority=("red", "yellow"),
        rules=(
            StateRule("yellow", ("yellow", "fire")),
            StateRule("red", ("red", "fire")),
        ),
        icon="mdi:fire",
    ),
    SensorDefinition(
        key="flooding",
        name="Flooding in Northern New Territories",
        states=(NONE, ACTIVE),
        priority=(ACTIVE,),
        rules=(StateRule(ACTIVE, ("flooding", "northern new territories")),),
        icon="mdi:water",
    ),
    SensorDefinition(
        key="thunderstorm",
        name="Thunderstorm",
        states=(NONE, ACTIVE),
        priority=(ACTIVE,),
        rules=(StateRule(ACTIVE, ("thunderstorm",)),),
        icon="mdi:weather-lightning",
    ),
    SensorDefinition(
        key="landslip",
        name="Landslip",
        states=(NONE, ACTIVE),
        priority=(ACTIVE,),
        rules=(StateRule(ACTIVE, ("landslip",)),),
        icon="mdi:landslide",
    ),
    SensorDefinition(
        key="strong_monsoon",
        name="Strong Monsoon",
        states=(NONE, ACTIVE),
        priority=(ACTIVE,),
        rules=(StateRule(ACTIVE, ("monsoon",)),),
        icon="mdi:weather-windy",
    ),
    SensorDefinition(
        key="frost",
        name="Frost",
        states=(NONE, ACTIVE),
        priority=(ACTIVE,),
        rules=(StateRule(ACTIVE, ("frost",)),),
        icon="mdi:snowflake",
    ),
    SensorDefinition(
        key="cold",
        name="Cold",
        states=(NONE, ACTIVE),
        priority=(ACTIVE,),
        rules=(StateRule(ACTIVE, ("cold",)),),
        icon="mdi:thermometer-low",
    ),
    SensorDefinition(
        key="very_hot",
        name="Very Hot",
        states=(NONE, ACTIVE),
        priority=(ACTIVE,),
        rules=(StateRule(ACTIVE, ("very hot",)),),
        icon="mdi:thermometer-high",
    ),
    SensorDefinition(
        key="tsunami",
        name="Tsunami",
        states=(NONE, ACTIVE),
        priority=(ACTIVE,),
        rules=(StateRule(ACTIVE, ("tsunami",)),),
        icon="mdi:waves",
    ),
)

SENSOR_KEYS: tuple[str, ...] = tuple(d.key for d in WARNING_SENSORS)


def parse_scan_interval(value: str | None) -> timedelta | None:
    """Map a stored frequency value to a timedelta (None = manual)."""
    if value in SCAN_INTERVAL_OPTIONS:
        return SCAN_INTERVAL_OPTIONS[value]
    return SCAN_INTERVAL_OPTIONS[DEFAULT_SCAN_INTERVAL]


def parse_titles(xml_data: str) -> list[str]:
    """Extract warning titles from the HKO RSS XML."""
    try:
        root = ET.fromstring(xml_data)
    except ET.ParseError:
        return []

    titles: list[str] = []
    for item in root.iter("item"):
        title = item.findtext("title")
        if title and title.strip():
            titles.append(title.strip())
    return titles


def is_warning_active(keywords: tuple[str, ...], titles: list[str]) -> bool:
    """Return True when any title contains all keywords."""
    return any(
        all(keyword in title.lower() for keyword in keywords) for title in titles
    )


def resolve_state(definition: SensorDefinition, titles: list[str]) -> str:
    """Return the highest-priority state that matches the given titles."""
    rules = {rule.state: rule for rule in definition.rules}
    for state in definition.priority:
        rule = rules.get(state)
        if rule is not None and is_warning_active(rule.keywords, titles):
            return state
    return NONE


def select_sensors(
    display_mode: str, custom_keys: list[str] | None = None
) -> list[SensorDefinition]:
    """Return the sensors to expose for a display mode."""
    if display_mode == "simple":
        return [d for d in WARNING_SENSORS if d.key in SIMPLE_KEYS]
    if display_mode == "custom":
        wanted = set(custom_keys or [])
        return [d for d in WARNING_SENSORS if d.key in wanted]
    # "all" and "tiered" both expose all ten; tiered keeps TIER_ORDER.
    if display_mode == "tiered":
        return sorted(
            WARNING_SENSORS, key=lambda d: TIER_ORDER.index(d.key)
        )
    return list(WARNING_SENSORS)
