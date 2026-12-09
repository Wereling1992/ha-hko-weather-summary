"""HKO Weather Warning Summary sensors and data coordinator."""

from __future__ import annotations

import logging
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import timedelta

import aiohttp

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.util import dt as dt_util

_LOGGER = logging.getLogger(__name__)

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


def slugify(name: str) -> str:
    """Return a Home Assistant safe object id segment."""
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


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


@dataclass
class HkoWeatherData:
    """Parsed HKO warning summary."""

    titles: list[str]
    last_updated: str | None


def parse_scan_interval(value: str | None) -> timedelta | None:
    """Turn a stored frequency value into a timedelta (or None for manual)."""
    if not value:
        value = DEFAULT_SCAN_INTERVAL
    if value in SCAN_INTERVAL_OPTIONS:
        return SCAN_INTERVAL_OPTIONS[value]
    match = re.fullmatch(r"(\d+)\s*([smhd])", value.strip().lower())
    if match:
        amount = int(match.group(1))
        factor = {"s": 1, "m": 60, "h": 3600, "d": 86400}[match.group(2)]
        return timedelta(seconds=amount * factor)
    try:
        return timedelta(seconds=int(value))
    except ValueError:
        _LOGGER.warning(
            "Unrecognised scan interval %r, falling back to daily", value
        )
        return timedelta(hours=24)


def parse_titles(xml_data: str) -> list[str]:
    """Extract warning titles from the HKO RSS XML."""
    try:
        root = ET.fromstring(xml_data)
    except ET.ParseError:
        _LOGGER.warning("HKO RSS response was not valid XML")
        return []

    titles: list[str] = []
    for item in root.iter("item"):
        title = item.findtext("title")
        if title and title.strip():
            titles.append(title.strip())
    return titles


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


class HkoWeatherCoordinator(DataUpdateCoordinator[HkoWeatherData]):
    """Fetch the HKO weather warning summary."""

    def __init__(
        self,
        hass: HomeAssistant,
        update_interval: timedelta | None,
    ) -> None:
        """Initialise the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=update_interval,
        )
        self._session = async_get_clientsession(hass)

    async def _async_update_data(self) -> HkoWeatherData:
        """Fetch and parse the RSS feed."""
        try:
            async with self._session.get(
                HKO_RSS_URL, timeout=aiohttp.ClientTimeout(total=15)
            ) as response:
                response.raise_for_status()
                xml_data = await response.text()
        except aiohttp.ClientError as err:
            raise UpdateFailed(f"Error fetching HKO warnings: {err}") from err

        return HkoWeatherData(
            titles=parse_titles(xml_data),
            last_updated=dt_util.now().isoformat(),
        )


def is_warning_active(keywords: tuple[str, ...], titles: list[str]) -> bool:
    """Return True when any title contains all keywords."""
    return any(
        all(keyword in title.lower() for keyword in keywords) for title in titles
    )


class HkoWeatherWarningSensor(CoordinatorEntity[HkoWeatherCoordinator]):
    """One sensor per HKO warning type."""

    _attr_has_entity_name = False
    _attr_icon = "mdi:weather-alert"

    def __init__(
        self,
        coordinator: HkoWeatherCoordinator,
        friendly_name: str,
        keywords: tuple[str, ...],
    ) -> None:
        """Initialise the sensor."""
        super().__init__(coordinator)
        self._friendly_name = friendly_name
        self._keywords = keywords
        slug = slugify(friendly_name)
        self._attr_name = f"HKO Weather Warning {friendly_name}"
        self._attr_unique_id = f"hko_weather_warning_{slug}"
        self._attr_suggested_object_id = f"hko_weather_warning_{slug}"

    @property
    def _active(self) -> bool:
        data = self.coordinator.data
        if data is None:
            return False
        return is_warning_active(self._keywords, data.titles)

    @property
    def available(self) -> bool:
        """Return whether the coordinator has usable data."""
        return self.coordinator.last_update_success

    @property
    def native_value(self) -> str | None:
        """Return 'Active' when issued, otherwise None (inactive)."""
        return "Active" if self._active else None

    @property
    def extra_state_attributes(self) -> dict[str, str | bool | None]:
        """Return the PLAN attributes."""
        data = self.coordinator.data
        return {
            "active": self._active,
            "last_updated": data.last_updated if data else None,
        }


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry,
    async_add_entities,
) -> None:
    """Set up the warning sensors for a config entry."""
    coordinator: HkoWeatherCoordinator = hass.data[DOMAIN][config_entry.entry_id]

    options = {**config_entry.data, **config_entry.options}
    display_mode = options.get("display_mode", DEFAULT_DISPLAY_MODE)
    custom_names = options.get("warnings")

    definitions = select_definitions(display_mode, custom_names)
    async_add_entities(
        HkoWeatherWarningSensor(coordinator, name, keywords)
        for name, keywords in definitions
    )
