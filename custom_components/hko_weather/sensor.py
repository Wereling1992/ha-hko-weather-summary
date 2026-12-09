"""HKO Weather Warning Summary sensors and data coordinator."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass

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
    DOMAIN,
    HKO_RSS_URL,
    NONE,
    POLL_INTERVAL,
    ConditionalFeedCache,
    SensorDefinition,
    WARNING_SENSORS,
    resolve_state,
)

_LOGGER = logging.getLogger(__name__)


@dataclass
class HkoWeatherData:
    """Parsed HKO warning summary."""

    titles: list[str]
    last_updated: str | None


class HkoWeatherCoordinator(DataUpdateCoordinator[HkoWeatherData]):
    """Poll the HKO summary every 60 seconds using conditional GET."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialise the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=POLL_INTERVAL,
        )
        self._session = async_get_clientsession(hass)
        self._cache = ConditionalFeedCache()

    async def _async_update_data(self) -> HkoWeatherData:
        """Fetch the RSS feed, reusing cached data on 304 Not Modified."""
        try:
            async with self._session.get(
                HKO_RSS_URL,
                headers=self._cache.request_headers(),
                timeout=aiohttp.ClientTimeout(total=15),
            ) as response:
                now_iso = dt_util.now().isoformat()
                if response.status == 304:
                    self._cache.handle_response(
                        304, response.headers, None, now_iso
                    )
                else:
                    response.raise_for_status()
                    xml_data = await response.text()
                    self._cache.handle_response(
                        response.status, response.headers, xml_data, now_iso
                    )
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as err:
            raise UpdateFailed(f"Error fetching HKO warnings: {err}") from err

        return HkoWeatherData(
            titles=list(self._cache.titles),
            last_updated=self._cache.last_updated,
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
    """Set up all eleven warning sensors for a config entry."""
    coordinator: HkoWeatherCoordinator = hass.data[DOMAIN][config_entry.entry_id]

    async_add_entities(
        HkoWeatherWarningSensor(coordinator, definition)
        for definition in WARNING_SENSORS
    )
