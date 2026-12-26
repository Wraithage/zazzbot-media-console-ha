"""The ZazzBot Media Console integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import ZmcApiClient
from .const import CONF_BASE_URL, CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL, DOMAIN, PLATFORMS
from .coordinator import ZmcDataUpdateCoordinator

ZmcConfigEntry = ConfigEntry[ZmcDataUpdateCoordinator]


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
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ZmcConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        await entry.runtime_data.async_stop_ws()
    return unload_ok
