"""HKO Weather Warning Summary config flow."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_SCAN_INTERVAL
from homeassistant.helpers import config_validation as cv

from .sensor import (
    DEFAULT_DISPLAY_MODE,
    DEFAULT_SCAN_INTERVAL,
    DISPLAY_MODES,
    DOMAIN,
    SCAN_INTERVAL_OPTIONS,
    WARNING_DEFINITIONS,
)

FREQUENCY_OPTIONS = list(SCAN_INTERVAL_OPTIONS)
DISPLAY_MODE_OPTIONS = list(DISPLAY_MODES)
WARNING_NAMES = [name for name, _keywords in WARNING_DEFINITIONS]


def _base_schema(default_mode: str, default_frequency: str) -> vol.Schema:
    """Build the display-mode + frequency selector."""
    return vol.Schema(
        {
            vol.Required("display_mode", default=default_mode): vol.In(
                DISPLAY_MODE_OPTIONS
            ),
            vol.Required(CONF_SCAN_INTERVAL, default=default_frequency): vol.In(
                FREQUENCY_OPTIONS
            ),
        }
    )


def _custom_schema(default_warnings: list[str] | None) -> vol.Schema:
    """Build the custom warning multi-select."""
    return vol.Schema(
        {
            vol.Required(
                "warnings",
                default=default_warnings or WARNING_NAMES,
            ): vol.All(cv.ensure_list, [vol.In(WARNING_NAMES)]),
        }
    )


class HkoWeatherConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the initial setup."""

    VERSION = 1
    CONNECTION_CLASS = "cloud_polling"

    def __init__(self) -> None:
        """Initialise the flow."""
        self._pending: dict[str, Any] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for display mode and update frequency."""
        if user_input is not None:
            # Both values were validated by vol.In.
            if user_input["display_mode"] == "custom":
                self._pending = user_input
                return await self.async_step_custom()
            return self.async_create_entry(
                title="HKO Weather Warning Summary",
                data=user_input,
            )

        return self.async_show_form(
            step_id="user",
            data_schema=_base_schema(DEFAULT_DISPLAY_MODE, DEFAULT_SCAN_INTERVAL),
            description_placeholders={
                "rss_url": "https://rss.weather.gov.hk/rss/WeatherWarningSummaryv2.xml",
                "modes": ", ".join(DISPLAY_MODES.values()),
            },
        )

    async def async_step_custom(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the user pick which of the 21 warnings to expose."""
        if user_input is not None:
            data = {**self._pending, "warnings": list(user_input["warnings"])}
            return self.async_create_entry(
                title="HKO Weather Warning Summary",
                data=data,
            )

        return self.async_show_form(
            step_id="custom",
            data_schema=_custom_schema(None),
        )

    @staticmethod
    def async_get_options_flow(config_entry) -> "HkoWeatherOptionsFlow":
        """Return the options flow."""
        return HkoWeatherOptionsFlow()


class HkoWeatherOptionsFlow(OptionsFlow):
    """Allow changing display mode and frequency later."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the options form."""
        if user_input is not None:
            if user_input["display_mode"] == "custom":
                self._pending = user_input
                return await self.async_step_custom()
            return self.async_create_entry(title="", data=user_input)

        current = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(
            step_id="init",
            data_schema=_base_schema(
                current.get("display_mode", DEFAULT_DISPLAY_MODE),
                current.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
            ),
        )

    def __init__(self) -> None:
        """Initialise the options flow."""
        self._pending: dict[str, Any] = {}

    async def async_step_custom(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick warnings for custom mode."""
        if user_input is not None:
            data = {**self._pending, "warnings": list(user_input["warnings"])}
            return self.async_create_entry(title="", data=data)

        current = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(
            step_id="custom",
            data_schema=_custom_schema(current.get("warnings")),
        )
