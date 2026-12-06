"""Constants and pure helpers for HKO Weather Warning Summary.

This module deliberately has no Home Assistant imports so it can be unit
tested without a running Home Assistant instance.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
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

# Display modes (PLAN Config Flow Options).
DISPLAY_MODES: dict[str, str] = {
    "all": "All 21",
    "simple": "Simple (5 key)",
    "tiered": "Tiered",
    "custom": "User Custom",
}
DEFAULT_DISPLAY_MODE = "all"

# The five "key" warnings used by Simple mode.
SIMPLE_KEYS: tuple[str, ...] = (
    "No.8 NE",
    "No.8 NW",
    "No.8 SE",
    "No.8 SW",
    "Black Rainstorm",
)

# Tier order used by Tiered mode (storm signals -> rainstorm -> others).
TIER_ORDER: tuple[str, ...] = (
    "Standby #1",
    "Strong Wind #3",
    "No.8 NE",
    "No.8 NW",
    "No.8 SE",
    "No.8 SW",
    "No.9",
    "No.10",
    "Amber Rainstorm",
    "Red Rainstorm",
    "Black Rainstorm",
)

# Friendly name -> keywords that must all appear in the RSS title (lower-case).
# The 21 warning types come from PLAN.md.
WARNING_DEFINITIONS: list[tuple[str, tuple[str, ...]]] = [
    ("Standby #1", ("standby",)),
    ("Strong Wind #3", ("strong wind",)),
    ("No.8 NE", ("no. 8", "northeast")),
    ("No.8 NW", ("no. 8", "northwest")),
    ("No.8 SE", ("no. 8", "southeast")),
    ("No.8 SW", ("no. 8", "southwest")),
    ("No.9", ("no. 9",)),
    ("No.10", ("no. 10",)),
    ("Amber Rainstorm", ("amber", "rainstorm")),
    ("Red Rainstorm", ("red", "rainstorm")),
    ("Black Rainstorm", ("black", "rainstorm")),
    ("Thunderstorm", ("thunderstorm",)),
    (
        "Special Announcement on Flooding in Northern New Territories",
        ("flooding", "northern new territories"),
    ),
    ("Landslip Warning", ("landslip",)),
    ("Strong Monsoon", ("monsoon",)),
    ("Frost", ("frost",)),
    ("Cold", ("cold",)),
    ("Very Hot", ("very hot",)),
    ("Yellow Fire Danger", ("yellow", "fire")),
    ("Red Fire Danger", ("red", "fire")),
    ("Tsunami", ("tsunami",)),
]


def slugify(name: str) -> str:
    """Return a Home Assistant safe object id segment."""
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def parse_scan_interval(value: str | None) -> timedelta | None:
    """Map a stored frequency value to a timedelta (None = manual).

    The config flow only stores one of SCAN_INTERVAL_OPTIONS; anything
    unknown falls back to the daily default.
    """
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


def select_definitions(
    display_mode: str, custom_names: list[str] | None
) -> list[tuple[str, tuple[str, ...]]]:
    """Return the warning definitions to expose for a display mode."""
    if display_mode == "simple":
        return [d for d in WARNING_DEFINITIONS if d[0] in SIMPLE_KEYS]
    if display_mode == "custom":
        wanted = set(custom_names or [])
        return [d for d in WARNING_DEFINITIONS if d[0] in wanted]
    if display_mode == "tiered":
        ordered = [d for name in TIER_ORDER for d in WARNING_DEFINITIONS if d[0] == name]
        ordered += [d for d in WARNING_DEFINITIONS if d[0] not in TIER_ORDER]
        return ordered
    return list(WARNING_DEFINITIONS)
