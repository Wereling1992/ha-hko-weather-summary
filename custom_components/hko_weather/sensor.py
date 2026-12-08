"""HKO Weather Warning Summary sensors and data coordinator."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import timedelta

import aiohttp

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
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
    NONE,
    SensorDefinition,
    parse_titles,
    resolve_state,
    select_sensors,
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


class HkoWeatherWarningSensor(CoordinatorEntity[HkoWeatherCoordinator], SensorEntity):
    """One merged warning sensor (enum)."""

    _attr_has_entity_name = True
    _attr_device_class = SensorDeviceClass.ENUM

    def __init__(
        self,
        coordinator: HkoWeatherCoordinator,
        definition: SensorDefinition,
    ) -> None:
        """Initialise the sensor."""
        super().__init__(coordinator)
        self._definition = definition
        self._attr_translation_key = definition.key
        self._attr_unique_id = f"hko_weather_{definition.key}"
        self._attr_suggested_object_id = f"hko_weather_{definition.key}"
        self._attr_options = list(definition.states)
        self._attr_icon = definition.icon

    @property
    def _state(self) -> str:
        data = self.coordinator.data
        if data is None:
            return NONE
        return resolve_state(self._definition, data.titles)

    @property
    def available(self) -> bool:
        """Return whether the coordinator has usable data."""
        return self.coordinator.last_update_success

    @property
    def native_value(self) -> str:
        """Return the merged state string."""
        return self._state

    @property
    def extra_state_attributes(self) -> dict[str, str | bool | None]:
        """Return the PLAN attributes."""
        data = self.coordinator.data
        return {
            "active": self._state != NONE,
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
    custom_keys = options.get("sensors")

    definitions = select_sensors(display_mode, custom_keys)
    async_add_entities(
        HkoWeatherWarningSensor(coordinator, definition)
        for definition in definitions
    )
