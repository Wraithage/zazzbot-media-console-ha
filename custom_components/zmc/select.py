"""Select platform for choosing ZMC Google Cast target and favorite channel."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import ZmcConfigEntry
from .const import DOMAIN
from .coordinator import ZmcDataUpdateCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZmcConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the ZMC target and channel selector entities."""
    async_add_entities(
        [
            ZmcTargetSelect(entry.runtime_data, entry.entry_id),
            ZmcChannelSelect(entry.runtime_data, entry.entry_id),
        ]
    )


class ZmcTargetSelect(CoordinatorEntity[ZmcDataUpdateCoordinator], SelectEntity):
    """Selects which Google Cast device or speaker group ZMC streams to."""

    _attr_has_entity_name = True
    _attr_name = "Target"
    _attr_icon = "mdi:cast"

    def __init__(self, coordinator: ZmcDataUpdateCoordinator, entry_id: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry_id}_target"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)},
            name="ZazzBot Media Console",
            manufacturer="ZazzBot",
            model="ZMC",
        )

    @property
    def options(self) -> list[str]:
        return list(self.coordinator.devices)

    @property
    def current_option(self) -> str | None:
        return self.coordinator.selected_target

    async def async_select_option(self, option: str) -> None:
        """Select a Cast target (exact string match preserved)."""
        if option not in self.coordinator.devices:
            raise HomeAssistantError(f"Unknown ZMC target: {option!r}")
        self.coordinator.set_selected_target(option)


class ZmcChannelSelect(CoordinatorEntity[ZmcDataUpdateCoordinator], SelectEntity):
    """Selects which configured ZMC favorite channel to stream."""

    _attr_has_entity_name = True
    _attr_name = "Channel"
    _attr_icon = "mdi:radio"

    def __init__(self, coordinator: ZmcDataUpdateCoordinator, entry_id: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry_id}_channel"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)},
            name="ZazzBot Media Console",
            manufacturer="ZazzBot",
            model="ZMC",
        )

    @property
    def options(self) -> list[str]:
        return self.coordinator.favorite_labels

    @property
    def current_option(self) -> str | None:
        return self.coordinator.selected_channel

    async def async_select_option(self, option: str) -> None:
        """Select a favorite channel for subsequent play/turn_on calls."""
        if option not in self.coordinator.favorite_labels:
            raise HomeAssistantError(f"Unknown ZMC favorite channel: {option!r}")
        self.coordinator.set_selected_channel(option)
