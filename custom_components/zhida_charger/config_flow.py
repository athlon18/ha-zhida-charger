"""Config flow for the Zhida Charger integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import ZhidaApi, ZhidaAuthError, ZhidaConnectionError, ZhidaError
from .const import (
    CONF_CORP_NO,
    CONF_PASSWORD,
    CONF_PHONE,
    CONF_PILE_CODE,
    CONF_PILE_NAME,
    DEFAULT_CORP_NO,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


class ZhidaChargerConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for a Zhida charger."""

    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._piles: list[dict[str, str]] = []

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            session = async_get_clientsession(self.hass)
            api = ZhidaApi(
                session,
                phone=user_input[CONF_PHONE].strip(),
                password=user_input[CONF_PASSWORD],
                corp_no=(user_input.get(CONF_CORP_NO) or DEFAULT_CORP_NO).strip(),
            )
            try:
                await api.async_login()
                piles = await api.async_get_piles()
            except ZhidaAuthError:
                errors["base"] = "invalid_auth"
            except ZhidaConnectionError:
                errors["base"] = "cannot_connect"
            except ZhidaError:
                _LOGGER.exception("Unexpected Zhida login error")
                errors["base"] = "unknown"
            else:
                if not piles:
                    errors["base"] = "no_piles"
                else:
                    self._data = {
                        CONF_PHONE: user_input[CONF_PHONE].strip(),
                        CONF_PASSWORD: user_input[CONF_PASSWORD],
                        CONF_CORP_NO: api.corp_no,
                        "token": api.token,
                    }
                    self._piles = piles
                    if len(piles) == 1:
                        return await self._async_create_entry(piles[0])
                    return await self.async_step_select_pile()

        schema = vol.Schema(
            {
                vol.Required(CONF_PHONE): str,
                vol.Required(CONF_PASSWORD): str,
                vol.Optional(CONF_CORP_NO, default=DEFAULT_CORP_NO): str,
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or {}),
            errors=errors,
        )

    async def async_step_select_pile(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        if user_input is not None:
            code = user_input[CONF_PILE_CODE]
            pile = next((item for item in self._piles if item["pile_code"] == code), None)
            if pile is not None:
                return await self._async_create_entry(pile)

        options = {
            item["pile_code"]: f"{item['pile_name']} ({item['pile_code']})"
            for item in self._piles
        }
        return self.async_show_form(
            step_id="select_pile",
            data_schema=vol.Schema({vol.Required(CONF_PILE_CODE): vol.In(options)}),
        )

    async def _async_create_entry(
        self, pile: dict[str, str]
    ) -> config_entries.ConfigFlowResult:
        unique_id = f"{self._data[CONF_CORP_NO]}_{pile['pile_code']}"
        await self.async_set_unique_id(unique_id)
        self._abort_if_unique_id_configured()
        data = {
            **self._data,
            CONF_PILE_CODE: pile["pile_code"],
            CONF_PILE_NAME: pile["pile_name"],
        }
        return self.async_create_entry(
            title=pile["pile_name"] or pile["pile_code"],
            data=data,
        )
