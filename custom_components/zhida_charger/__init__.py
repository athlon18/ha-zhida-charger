"""Home Assistant integration for Zhida home EV chargers."""

from __future__ import annotations

import logging

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import ZhidaApi
from .const import (
    ATTR_CHARGE_NOW,
    ATTR_ENABLED,
    ATTR_END_TIME,
    ATTR_REPEAT,
    ATTR_START_TIME,
    CONF_CORP_NO,
    CONF_PASSWORD,
    CONF_PHONE,
    CONF_PILE_CODE,
    CONF_PILE_NAME,
    DEFAULT_CORP_NO,
    DOMAIN,
    PLATFORMS,
    SERVICE_SET_SCHEDULE,
)
from .coordinator import ZhidaCoordinator

_LOGGER = logging.getLogger(__name__)

TIME_PATTERN = r"^([01]\d|2[0-3]):[0-5]\d$"

SERVICE_SET_SCHEDULE_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_START_TIME): vol.All(str, vol.Match(TIME_PATTERN)),
        vol.Optional(ATTR_END_TIME): vol.All(str, vol.Match(TIME_PATTERN)),
        vol.Optional(ATTR_ENABLED): bool,
        vol.Optional(ATTR_REPEAT): vol.In(["daily", "once"]),
        vol.Optional(ATTR_CHARGE_NOW, default=False): bool,
        vol.Optional("entry_id"): str,
    }
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the integration."""
    hass.data.setdefault(DOMAIN, {})
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up a Zhida charger from a config entry."""
    session = async_get_clientsession(hass)

    def _persist_token(token: str) -> None:
        if entry.data.get("token") == token:
            return
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, "token": token}
        )

    api = ZhidaApi(
        session,
        phone=entry.data[CONF_PHONE],
        password=entry.data[CONF_PASSWORD],
        corp_no=entry.data.get(CONF_CORP_NO, DEFAULT_CORP_NO),
        pile_code=entry.data[CONF_PILE_CODE],
        token=entry.data.get("token"),
        on_token_update=_persist_token,
    )
    coordinator = ZhidaCoordinator(
        hass,
        api,
        entry.data.get(CONF_PILE_NAME) or entry.data[CONF_PILE_CODE],
    )
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        "api": api,
        "coordinator": coordinator,
    }
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    _async_register_services(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
        if not hass.data.get(DOMAIN):
            hass.services.async_remove(DOMAIN, SERVICE_SET_SCHEDULE)
    return unload_ok


def _async_register_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, SERVICE_SET_SCHEDULE):
        return

    async def _async_handle_set_schedule(call: ServiceCall) -> ServiceResponse:
        entries = hass.data.get(DOMAIN, {})
        if not entries:
            raise HomeAssistantError("No Zhida charger is configured")

        entry_id = call.data.get("entry_id")
        if entry_id:
            item = entries.get(entry_id)
            if not item:
                raise HomeAssistantError(f"Unknown config entry: {entry_id}")
            coordinator: ZhidaCoordinator = item["coordinator"]
        elif len(entries) == 1:
            coordinator = next(iter(entries.values()))["coordinator"]
        else:
            raise HomeAssistantError(
                "Multiple Zhida chargers are configured; pass entry_id to select one"
            )

        try:
            note = await coordinator.async_update_schedule(
                start_time=call.data.get(ATTR_START_TIME),
                end_time=call.data.get(ATTR_END_TIME),
                enabled=call.data.get(ATTR_ENABLED),
                repeat=call.data.get(ATTR_REPEAT),
                charge_now=bool(call.data.get(ATTR_CHARGE_NOW, False)),
            )
        except Exception as err:  # noqa: BLE001 - surface as HA service error
            raise HomeAssistantError(f"Failed to update Zhida reservation: {err}") from err
        if note:
            _LOGGER.warning("Zhida reservation saved with server note: %s", note)
        return {"ok": True, "note": note}

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_SCHEDULE,
        _async_handle_set_schedule,
        schema=SERVICE_SET_SCHEDULE_SCHEMA,
        supports_response=True,
    )
