"""Select platform for the Zhida Charger integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ZhidaCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: ZhidaCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities([ZhidaRepeatSelect(coordinator, entry)])


class ZhidaRepeatSelect(CoordinatorEntity[ZhidaCoordinator], SelectEntity):
    """Choose whether the reservation repeats daily or once."""

    _attr_has_entity_name = True
    _attr_translation_key = "repeat"
    _attr_icon = "mdi:calendar-repeat"
    _attr_options = ["daily", "once"]

    def __init__(self, coordinator: ZhidaCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_repeat"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.pile_code or entry.entry_id)},
            manufacturer="Zhida",
            model="Home EV Charger",
            name=coordinator.display_name,
        )

    @property
    def current_option(self) -> str | None:
        return self.coordinator.repeat

    async def async_select_option(self, option: str) -> None:
        try:
            await self.coordinator.async_update_schedule(repeat=option)
        except Exception as err:  # noqa: BLE001
            raise HomeAssistantError(f"Failed to update repeat mode: {err}") from err
