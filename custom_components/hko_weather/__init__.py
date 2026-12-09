"""HKO Weather Warning Summary integration."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .sensor import HkoWeatherCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS = ["sensor"]

# Keys written by v1/v2 entries that no longer exist in v3.
LEGACY_ENTRY_KEYS = frozenset({"display_mode", "scan_interval", "sensors"})


async def async_migrate_entry(
    hass: HomeAssistant, config_entry: ConfigEntry
) -> bool:
    """Migrate v1/v2 entries to v3 by stripping removed option keys."""
    if config_entry.version < 3:
        old_version = config_entry.version
        new_data = {
            key: value
            for key, value in config_entry.data.items()
            if key not in LEGACY_ENTRY_KEYS
        }
        new_options = {
            key: value
            for key, value in config_entry.options.items()
            if key not in LEGACY_ENTRY_KEYS
        }
        hass.config_entries.async_update_entry(
            config_entry,
            data=new_data,
            options=new_options,
            version=3,
        )
        _LOGGER.info(
            "Migrated HKO Weather Warning Summary entry from version %s to 3",
            old_version,
        )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up HKO Weather Warning Summary from a config entry."""
    _LOGGER.info("Setting up HKO Weather Warning Summary")

    coordinator = HkoWeatherCoordinator(hass)
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return unload_ok
