"""DataUpdateCoordinator for ZazzBot Media Console."""

from __future__ import annotations

from datetime import timedelta
import logging
import time
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ZmcApiClient, ZmcApiError
from .const import DISCOVERY_REFRESH_SECONDS, DOMAIN, EVENT_DISCORD_ALERT

_LOGGER = logging.getLogger(__name__)


class ZmcDataUpdateCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinates WebSocket push updates, metadata polling fallback, and discovery."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: ZmcApiClient,
        scan_interval: int,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=scan_interval),
        )
        self.client = client
        self.devices: list[str] = []
        self.favorites: list[dict[str, Any]] = []
        self.channels: list[dict[str, Any]] = []
        self.volumes: dict[str, float] = {}
        self.selected_target: str | None = None
        self._last_discovery_refresh: float = 0.0
        self._ws = client.create_ws_client(
            on_message=self._handle_ws_message,
            on_state_change=self._handle_ws_state_change,
        )

    @property
    def ws_connected(self) -> bool:
        """Return True when the ZMC WebSocket stream is connected."""
        return self._ws.connected

    def start_ws(self) -> None:
        """Start the persistent WebSocket listener."""
        self._ws.start()

    async def async_stop_ws(self) -> None:
        """Stop the persistent WebSocket listener."""
        await self._ws.stop()

    def _sync_selected_target(self, metadata: dict[str, Any]) -> None:
        """Keep selected_target aligned with the active target while playing."""
        active_target = metadata.get("target") or ""
        if metadata.get("is_playing") and active_target in self.devices:
            self.selected_target = active_target

    def _handle_ws_state_change(self, connected: bool) -> None:
        """Notify entities when WS connectivity changes."""
        _LOGGER.debug("ZMC WebSocket connected=%s", connected)
        self.async_update_listeners()

    def _handle_ws_message(self, msg: dict[str, Any]) -> None:
        """Handle inbound WebSocket messages from ZMC."""
        msg_type = msg.get("type")
        data = msg.get("data")

        if msg_type == "metadata" and isinstance(data, dict):
            self._sync_selected_target(data)
            if not data.get("is_playing"):
                self.volumes.clear()
            self.async_set_updated_data(data)
            return

        if msg_type == "devices" and isinstance(data, list):
            self.devices = [str(d) for d in data]
            if self.devices and (
                self.selected_target is None or self.selected_target not in self.devices
            ):
                self.selected_target = self.devices[0]
            self.async_update_listeners()
            return

        if msg_type == "volumes" and isinstance(data, list):
            new_volumes: dict[str, float] = {}
            for item in data:
                if (
                    isinstance(item, dict)
                    and "name" in item
                    and item.get("level") is not None
                ):
                    try:
                        new_volumes[str(item["name"])] = float(item["level"])
                    except (TypeError, ValueError):
                        continue
            self.volumes = new_volumes
            self.async_update_listeners()
            return

        if msg_type == "discord_alert" and isinstance(data, dict):
            self.hass.bus.async_fire(EVENT_DISCORD_ALERT, data)
            return

    def set_selected_target(self, target: str) -> None:
        """Persist the user's chosen Cast target for subsequent play calls."""
        if target in self.devices:
            self.selected_target = target
            self.async_update_listeners()

    async def async_set_volume(self, target: str, level: float) -> None:
        """Set volume for a Cast target via WebSocket."""
        clamped = max(0.0, min(1.0, float(level)))
        await self._ws.async_set_volume(target, clamped)
        self.volumes[target] = clamped
        self.async_update_listeners()

    async def async_refresh_discovery(self) -> None:
        """Refresh Cast targets, favorites, and channel catalog."""
        self.devices = await self.client.async_get_devices()
        self.favorites = await self.client.async_get_favorites()
        self.channels = await self.client.async_get_channels()
        self._last_discovery_refresh = time.monotonic()

        # Default to the first available target if none selected or old target vanished.
        if self.devices and (
            self.selected_target is None or self.selected_target not in self.devices
        ):
            self.selected_target = self.devices[0]

    def resolve_channel_id(self, source_label: str) -> str | None:
        """Map a human-readable source label (favorite or channel) to a ZMC channel ID."""
        for fav in self.favorites:
            label = fav.get("label") or fav.get("id")
            if label == source_label or fav.get("id") == source_label:
                return fav.get("id")
        for ch in self.channels:
            num = ch.get("num")
            name = ch.get("name")
            if source_label in (f"{num} - {name}", name, ch.get("id")):
                return ch.get("id")
        return None

    async def _async_update_data(self) -> dict[str, Any]:
        """Periodically refresh discovery lists and poll metadata when WS is offline."""
        try:
            now = time.monotonic()
            if (
                not self._last_discovery_refresh
                or (now - self._last_discovery_refresh) >= DISCOVERY_REFRESH_SECONDS
            ):
                await self.async_refresh_discovery()

            if self.ws_connected and self.data is not None:
                return self.data

            metadata = await self.client.async_get_metadata()
        except ZmcApiError as err:
            raise UpdateFailed(f"Error communicating with ZMC: {err}") from err

        self._sync_selected_target(metadata)
        return metadata
