"""Config flow for ZazzBot Media Console."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import ZmcApiClient, ZmcApiError, ZmcConnectionError
from .const import CONF_BASE_URL, CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL, DOMAIN

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_BASE_URL, default="http://192.168.1.100:8080"): str,
        vol.Optional(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=60)
        ),
    }
)


class ZmcConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for ZazzBot Media Console."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            base_url = user_input[CONF_BASE_URL].strip().rstrip("/")
            if not base_url.startswith(("http://", "https://")):
                base_url = f"http://{base_url}"

            session = async_get_clientsession(self.hass)
            client = ZmcApiClient(base_url, session)

            try:
                await client.async_get_metadata()
                await client.async_get_devices()
            except ZmcConnectionError:
                errors["base"] = "cannot_connect"
            except ZmcApiError:
                errors["base"] = "invalid_response"
            else:
                await self.async_set_unique_id(base_url)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"ZMC ({base_url})",
                    data={
                        CONF_BASE_URL: base_url,
                        CONF_SCAN_INTERVAL: user_input[CONF_SCAN_INTERVAL],
                    },
                )

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )
