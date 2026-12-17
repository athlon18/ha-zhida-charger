"""Switch platform for the Zhida Charger integration."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ZhidaCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: ZhidaCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities(
        [
            ZhidaChargingSwitch(coordinator, entry),
            ZhidaReservationSwitch(coordinator, entry),
        ]
    )


class _ZhidaBaseSwitch(CoordinatorEntity[ZhidaCoordinator], SwitchEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator: ZhidaCoordinator, entry: ConfigEntry, key: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.pile_code or entry.entry_id)},
            manufacturer="Zhida",
            model="Home EV Charger",
            name=coordinator.display_name,
        )


class ZhidaChargingSwitch(_ZhidaBaseSwitch):
    """Start or stop charging immediately."""

    _attr_translation_key = "charging"
    _attr_icon = "mdi:ev-plug-type2"

    def __init__(self, coordinator: ZhidaCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "charging")

    @property
    def is_on(self) -> bool:
        return self.coordinator.is_charging

    async def async_turn_on(self, **kwargs: Any) -> None:
        try:
            await self.coordinator.async_start_charging()
        except Exception as err:  # noqa: BLE001
            raise HomeAssistantError(f"Failed to start charging: {err}") from err

    async def async_turn_off(self, **kwargs: Any) -> None:
        try:
            await self.coordinator.async_stop_charging()
        except Exception as err:  # noqa: BLE001
            raise HomeAssistantError(f"Failed to stop charging: {err}") from err


class ZhidaReservationSwitch(_ZhidaBaseSwitch):
    """Enable or disable the charging reservation."""

    _attr_translation_key = "reservation"
    _attr_icon = "mdi:calendar-clock"

    def __init__(self, coordinator: ZhidaCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "reservation")

    @property
    def is_on(self) -> bool:
        return self.coordinator.reservation_on

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set_enabled(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set_enabled(False)

    async def _set_enabled(self, enabled: bool) -> None:
        try:
            note = await self.coordinator.async_update_schedule(enabled=enabled)
        except Exception as err:  # noqa: BLE001
            raise HomeAssistantError(f"Failed to update reservation: {err}") from err
        if note:
            _LOGGER.warning("Reservation updated with a server note: %s", note)
