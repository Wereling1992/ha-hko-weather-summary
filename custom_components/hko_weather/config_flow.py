"""HKO Weather Warning Summary config flow (11 merged sensors)."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import DOMAIN, HKO_RSS_URL


class HkoWeatherConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the initial setup.

    Display mode and update frequency were removed in v2.0.0: all eleven
    sensors are always exposed and the coordinator polls every 60 seconds.
    """

    VERSION = 3

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show a confirmation form, then create the single entry."""
        if user_input is not None:
            return self.async_create_entry(
                title="HKO Weather Warning Summary",
                data={},
            )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({}),
            description_placeholders={"rss_url": HKO_RSS_URL},
        )
