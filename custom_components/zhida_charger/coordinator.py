"""Data update coordinator for the Zhida Charger integration."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ZhidaApi, ZhidaError, ZhidaAuthError
from .const import CODE_TO_REPEAT, DEFAULT_SCAN_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)


class ZhidaCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Poll a Zhida charger and expose normalized helpers."""

    def __init__(self, hass: HomeAssistant, api: ZhidaApi, name: str) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{name}",
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )
        self.api = api
        self.pile_name = name

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self.api.async_get_pile()
        except ZhidaAuthError as err:
            raise UpdateFailed(f"Authentication with Zhida cloud failed: {err}") from err
        except ZhidaError as err:
            raise UpdateFailed(f"Unable to update Zhida charger: {err}") from err

    @property
    def raw(self) -> dict[str, Any]:
        return self.data or {}

    @property
    def pile_code(self) -> str:
        return str(self.raw.get("pileCode") or self.api.pile_code or "")

    @property
    def display_name(self) -> str:
        return str(self.raw.get("pileName") or self.pile_name)

    @property
    def status_text(self) -> str:
        return str(
            self.raw.get("pileStatusDetailName")
            or self.raw.get("pileStatusName")
            or "未知"
        )

    @property
    def online(self) -> bool:
        value = str(self.raw.get("networkStatus") or "").upper()
        return value in ("Y", "1", "ON", "01", "TRUE")

    @property
    def reservation_on(self) -> bool:
        return str(self.raw.get("onOff") or "").upper() == "ON"

    @property
    def start_time(self) -> str:
        return str(self.raw.get("startChargeTime") or "22:00")

    @property
    def end_time(self) -> str:
        return str(self.raw.get("endChargeTime") or "08:00")

    @property
    def repeat(self) -> str:
        code = str(self.raw.get("repeatTypeCode") or "11")
        return CODE_TO_REPEAT.get(code, "daily")

    @property
    def charge_type(self) -> str:
        code = str(self.raw.get("chargeTypeCode") or "")
        if code == "01" or self.end_time in ("00:00", "24:00"):
            return "full"
        return "time"

    @property
    def is_charging(self) -> bool:
        text = " ".join(
            str(self.raw.get(key) or "")
            for key in ("pileStatusDetailName", "pileStatusName", "workStatusName")
        )
        if any(word in text for word in ("未充电", "停止充电", "已停止")):
            return False
        return any(word in text for word in ("充电中", "正在充电", "充电状态"))

    @property
    def soc(self) -> float | None:
        return _as_float(self.raw.get("soc"))

    @property
    def current_power(self) -> float | None:
        return _as_float(self.raw.get("currentP"))

    @property
    def current_voltage(self) -> float | None:
        return _as_float(self.raw.get("currentU"))

    @property
    def current_current(self) -> float | None:
        return _as_float(self.raw.get("currentI"))

    @property
    def energy(self) -> float | None:
        return _as_float(self.raw.get("energyVal"))

    @property
    def updated_at(self) -> str | None:
        value = self.raw.get("updateDate")
        return str(value) if value else None

    async def async_start_charging(self) -> None:
        await self.api.async_start_charging()
        await self.async_refresh()

    async def async_stop_charging(self) -> None:
        await self.api.async_stop_charging()
        await self.async_refresh()

    async def async_update_schedule(
        self,
        *,
        start_time: str | None = None,
        end_time: str | None = None,
        enabled: bool | None = None,
        repeat: str | None = None,
        charge_now: bool = False,
    ) -> str | None:
        start = start_time or self.start_time or "22:00"
        end = end_time if end_time is not None else (self.end_time or "08:00")
        turned_on = self.reservation_on if enabled is None else enabled
        repeat_value = repeat or self.repeat or "daily"
        note = await self.api.async_set_schedule(
            start_time=start,
            end_time=end,
            enabled=turned_on,
            repeat=repeat_value,
            charge_now=charge_now,
        )
        await self.async_refresh()
        return note


def _as_float(value: Any) -> float | None:
    if value in (None, "", "--"):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
