"""The ZazzBot Media Console integration."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import ZmcApiClient, ZmcApiError
from .const import (
    ATTR_CHANNEL,
    ATTR_TARGET,
    CONF_BASE_URL,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    PLATFORMS,
    SERVICE_PLAY_CHANNEL,
)
from .coordinator import ZmcDataUpdateCoordinator

ZmcConfigEntry = ConfigEntry[ZmcDataUpdateCoordinator]

SERVICE_PLAY_CHANNEL_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_ENTITY_ID): cv.entity_id,
        vol.Required(ATTR_CHANNEL): cv.string,
        vol.Optional(ATTR_TARGET): cv.string,
    }
)


def _resolve_coordinator(
    hass: HomeAssistant, entity_id: str | None
) -> ZmcDataUpdateCoordinator:
    """Resolve the ZMC coordinator for an optional entity_id."""
    entries = [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if getattr(entry, "runtime_data", None) is not None
    ]
    if not entries:
        raise HomeAssistantError("No ZazzBot Media Console instance is configured.")

    if entity_id:
        ent_reg = er.async_get(hass)
        ent = ent_reg.async_get(entity_id)
        if ent is not None:
            for entry in entries:
                if entry.entry_id == ent.config_entry_id:
                    return entry.runtime_data
        raise HomeAssistantError(
            f"Entity {entity_id!r} does not belong to a ZazzBot Media Console entry."
        )

    if len(entries) == 1:
        return entries[0].runtime_data

    raise HomeAssistantError(
        "Multiple ZazzBot Media Console instances are configured; specify entity_id."
    )


async def async_setup_entry(hass: HomeAssistant, entry: ZmcConfigEntry) -> bool:
    """Set up ZazzBot Media Console from a config entry."""
    base_url = entry.data[CONF_BASE_URL]
    scan_interval = entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)

    session = async_get_clientsession(hass)
    client = ZmcApiClient(base_url, session)
    coordinator = ZmcDataUpdateCoordinator(hass, client, scan_interval)

    await coordinator.async_config_entry_first_refresh()
    coordinator.start_ws()

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    if not hass.services.has_service(DOMAIN, SERVICE_PLAY_CHANNEL):

        async def _handle_play_channel(call: ServiceCall) -> None:
            coord = _resolve_coordinator(hass, call.data.get(ATTR_ENTITY_ID))
            channel = call.data[ATTR_CHANNEL]
            target = call.data.get(ATTR_TARGET)
            try:
                await coord.async_play_channel(channel, target)
            except ZmcApiError as err:
                raise HomeAssistantError(
                    f"Failed to start ZMC playback: {err}"
                ) from err

        hass.services.async_register(
            DOMAIN,
            SERVICE_PLAY_CHANNEL,
            _handle_play_channel,
            schema=SERVICE_PLAY_CHANNEL_SCHEMA,
        )

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ZmcConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        await entry.runtime_data.async_stop_ws()
        remaining = [
            e
            for e in hass.config_entries.async_entries(DOMAIN)
            if e.entry_id != entry.entry_id and getattr(e, "runtime_data", None) is not None
        ]
        if not remaining and hass.services.has_service(DOMAIN, SERVICE_PLAY_CHANNEL):
            hass.services.async_remove(DOMAIN, SERVICE_PLAY_CHANNEL)
    return unload_ok
