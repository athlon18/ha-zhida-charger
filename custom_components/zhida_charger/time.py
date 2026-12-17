"""Time platform for the Zhida Charger integration."""

from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity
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
    async_add_entities(
        [
            ZhidaStartTimeEntity(coordinator, entry),
            ZhidaEndTimeEntity(coordinator, entry),
        ]
    )


def _parse_time(value: str) -> time | None:
    try:
        hour_text, minute_text = value.strip().split(":", 1)
        return time(hour=int(hour_text), minute=int(minute_text))
    except (ValueError, AttributeError):
        return None


class _ZhidaTimeEntity(CoordinatorEntity[ZhidaCoordinator], TimeEntity):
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

    async def _set_time(self, **kwargs: str) -> None:
        try:
            await self.coordinator.async_update_schedule(**kwargs)
        except Exception as err:  # noqa: BLE001
            raise HomeAssistantError(f"Failed to update reservation time: {err}") from err


class ZhidaStartTimeEntity(_ZhidaTimeEntity):
    """Reservation start time."""

    _attr_translation_key = "start_time"
    _attr_icon = "mdi:clock-start"

    def __init__(self, coordinator: ZhidaCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "start_time")

    @property
    def native_value(self) -> time | None:
        return _parse_time(self.coordinator.start_time)

    async def async_set_value(self, value: time) -> None:
        await self._set_time(start_time=value.strftime("%H:%M"))


class ZhidaEndTimeEntity(_ZhidaTimeEntity):
    """Reservation end time; 00:00 means charge until full."""

    _attr_translation_key = "end_time"
    _attr_icon = "mdi:clock-end"

    def __init__(self, coordinator: ZhidaCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "end_time")

    @property
    def native_value(self) -> time | None:
        return _parse_time(self.coordinator.end_time)

    async def async_set_value(self, value: time) -> None:
        await self._set_time(end_time=value.strftime("%H:%M"))
