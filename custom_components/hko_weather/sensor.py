"""HKO Weather Warning Summary sensors and data coordinator."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime

import aiohttp

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import EntityCategory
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

DEVICE_NAME = "HKO Weather Warning Summary"


@dataclass
class HkoWeatherData:
    """Parsed HKO warning summary."""

    titles: list[str]
    hko_published: datetime | None
    published_source: str | None
    last_fetch_local: str | None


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
            hko_published=self._cache.hko_published,
            published_source=self._cache.published_source,
            last_fetch_local=self._cache.last_fetch_local,
        )


class HkoWeatherBaseEntity(
    CoordinatorEntity[HkoWeatherCoordinator], SensorEntity
):
    """Shared base entity attaching every sensor to one device page."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: HkoWeatherCoordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialise the entity and its shared DeviceInfo."""
        super().__init__(coordinator)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=DEVICE_NAME,
            manufacturer="Hong Kong Observatory",
            model="Weather Warning Summary RSS",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=HKO_RSS_URL,
        )

    @property
    def available(self) -> bool:
        """Return whether the coordinator has usable data."""
        return self.coordinator.last_update_success


class HkoWeatherWarningSensor(HkoWeatherBaseEntity):
    """One merged warning sensor (enum)."""

    _attr_device_class = SensorDeviceClass.ENUM

    def __init__(
        self,
        coordinator: HkoWeatherCoordinator,
        entry: ConfigEntry,
        definition: SensorDefinition,
    ) -> None:
        """Initialise the sensor."""
        super().__init__(coordinator, entry)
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
    def native_value(self) -> str:
        """Return the merged state string."""
        return self._state

    @property
    def extra_state_attributes(self) -> dict[str, str | bool | None]:
        """Return the PLAN attributes."""
        data = self.coordinator.data
        published = data.hko_published if data else None
        return {
            "active": self._state != NONE,
            "hko_published": published.isoformat() if published else None,
            "last_fetch_local": data.last_fetch_local if data else None,
        }


class HkoWeatherLastUpdateSensor(HkoWeatherBaseEntity):
    """Diagnostic sensor exposing the HKO feed publish time."""

    _attr_translation_key = "last_update"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:clock-outline"

    def __init__(
        self,
        coordinator: HkoWeatherCoordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialise the Last Update sensor."""
        super().__init__(coordinator, entry)
        self._attr_unique_id = "hko_weather_last_update"
        self._attr_suggested_object_id = "hko_weather_last_update"

    @property
    def native_value(self) -> datetime | None:
        """Return the HKO publish time, or None when unavailable."""
        data = self.coordinator.data
        return data.hko_published if data else None

    @property
    def extra_state_attributes(self) -> dict[str, str | None]:
        """Return which source supplied the timestamp."""
        data = self.coordinator.data
        return {
            "source": data.published_source if data else None,
            "last_fetch_local": data.last_fetch_local if data else None,
        }


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities,
) -> None:
    """Set up all eleven warning sensors and the Last Update sensor."""
    coordinator: HkoWeatherCoordinator = hass.data[DOMAIN][config_entry.entry_id]

    entities: list[SensorEntity] = [
        HkoWeatherWarningSensor(coordinator, config_entry, definition)
        for definition in WARNING_SENSORS
    ]
    entities.append(HkoWeatherLastUpdateSensor(coordinator, config_entry))
    async_add_entities(entities)
