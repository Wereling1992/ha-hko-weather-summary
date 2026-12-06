"""HKO Weather Warning Summary sensors and data coordinator."""

from __future__ import annotations

import asyncio
import logging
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

from .const import (
    DEFAULT_DISPLAY_MODE,
    DOMAIN,
    HKO_RSS_URL,
    is_warning_active,
    parse_titles,
    select_definitions,
    slugify,
)

_LOGGER = logging.getLogger(__name__)


@dataclass
class HkoWeatherData:
    """Parsed HKO warning summary."""

    titles: list[str]
    last_updated: str | None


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
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise UpdateFailed(f"Error fetching HKO warnings: {err}") from err

        return HkoWeatherData(
            titles=parse_titles(xml_data),
            last_updated=dt_util.now().isoformat(),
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
