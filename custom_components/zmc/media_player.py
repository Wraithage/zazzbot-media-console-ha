"""Media player platform for ZazzBot Media Console."""

from __future__ import annotations

from typing import Any

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import ZmcConfigEntry
from .api import ZmcApiError
from .const import DOMAIN
from .coordinator import ZmcDataUpdateCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZmcConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the ZMC media player entity."""
    async_add_entities([ZmcMediaPlayer(entry.runtime_data, entry.entry_id)])


class ZmcMediaPlayer(CoordinatorEntity[ZmcDataUpdateCoordinator], MediaPlayerEntity):
    """Represents a ZazzBot Media Console instance."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_device_class = MediaPlayerDeviceClass.SPEAKER
    _attr_media_content_type = MediaType.MUSIC
    _attr_supported_features = (
        MediaPlayerEntityFeature.STOP
        | MediaPlayerEntityFeature.TURN_OFF
        | MediaPlayerEntityFeature.SELECT_SOURCE
        | MediaPlayerEntityFeature.VOLUME_SET
    )

    def __init__(self, coordinator: ZmcDataUpdateCoordinator, entry_id: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry_id}_player"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)},
            name="ZazzBot Media Console",
            manufacturer="ZazzBot",
            model="ZMC",
        )

    @property
    def _meta(self) -> dict[str, Any]:
        return self.coordinator.data or {}

    @property
    def state(self) -> MediaPlayerState:
        """Return playing when ZMC reports an active stream, otherwise idle."""
        return (
            MediaPlayerState.PLAYING
            if self._meta.get("is_playing")
            else MediaPlayerState.IDLE
        )

    @property
    def media_title(self) -> str | None:
        return self._meta.get("title") or None

    @property
    def media_artist(self) -> str | None:
        return self._meta.get("artist") or None

    @property
    def media_album_name(self) -> str | None:
        return self._meta.get("album") or None

    @property
    def media_channel(self) -> str | None:
        return self._meta.get("channel_name") or None

    @property
    def media_image_url(self) -> str | None:
        return self.coordinator.client.resolve_url(self._meta.get("art_url"))

    @property
    def source(self) -> str | None:
        if not self._meta.get("is_playing"):
            return None
        return self._meta.get("channel_name") or None

    @property
    def source_list(self) -> list[str]:
        """Expose configured favorites as the quick source list."""
        return [
            fav.get("label") or fav.get("id")
            for fav in self.coordinator.favorites
            if fav.get("id")
        ]

    @property
    def volume_level(self) -> float | None:
        """Return volume level (0.0..1.0) for the active or selected target."""
        target = self._meta.get("target") or self.coordinator.selected_target or ""
        if target in self.coordinator.volumes:
            return self.coordinator.volumes[target]
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "target": self._meta.get("target") or "",
            "selected_target": self.coordinator.selected_target or "",
            "channel_number": self._meta.get("channel_number") or "",
            "show_title": self._meta.get("show_title") or "",
            "release_year": self._meta.get("release_year") or "",
            "ws_connected": self.coordinator.ws_connected,
            "volumes": dict(self.coordinator.volumes),
        }

    async def async_set_volume_level(self, volume: float) -> None:
        """Set volume level (0.0..1.0) on the active or selected Cast target."""
        target = self._meta.get("target") or self.coordinator.selected_target or ""
        if not target:
            raise HomeAssistantError("No Cast target is active or selected for ZMC.")
        try:
            await self.coordinator.async_set_volume(target, volume)
        except ZmcApiError as err:
            raise HomeAssistantError(f"Failed to set ZMC volume: {err}") from err

    async def async_select_source(self, source: str) -> None:
        """Start streaming the selected source to the currently selected target."""
        target = self.coordinator.selected_target
        if not target:
            raise HomeAssistantError("No Cast target is selected for ZMC.")

        channel_id = self.coordinator.resolve_channel_id(source)
        if not channel_id:
            raise HomeAssistantError(f"Unknown ZMC channel or favorite: {source}")

        try:
            await self.coordinator.client.async_play(target, channel_id)
        except ZmcApiError as err:
            raise HomeAssistantError(f"Failed to start ZMC playback: {err}") from err

        await self.coordinator.async_request_refresh()

    async def async_media_stop(self) -> None:
        """Stop the active ZMC stream."""
        target = self._meta.get("target") or self.coordinator.selected_target or ""
        if not target:
            return
        try:
            await self.coordinator.client.async_stop(target)
        except ZmcApiError as err:
            raise HomeAssistantError(f"Failed to stop ZMC playback: {err}") from err

        await self.coordinator.async_request_refresh()

    async def async_turn_off(self) -> None:
        """Alias turn_off to stop for convenience in HA cards and automations."""
        await self.async_media_stop()
