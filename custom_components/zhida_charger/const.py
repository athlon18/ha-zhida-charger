"""Constants for the Zhida Charger integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "zhida_charger"
PLATFORMS: Final = ["sensor", "switch", "select", "time"]

CONF_PHONE: Final = "phone"
CONF_PASSWORD: Final = "password"
CONF_CORP_NO: Final = "corp_no"
CONF_PILE_CODE: Final = "pile_code"
CONF_PILE_NAME: Final = "pile_name"

DEFAULT_NAME: Final = "Zhida Charger"
DEFAULT_SCAN_INTERVAL: Final = 60

API_BASE_URL: Final = "http://iot.shzhida.com:6771"
API_TIMEOUT: Final = 15

# Application-level company code used by the official mobile app.
# It is not a user secret and can be overridden in the config entry data if needed.
DEFAULT_CORP_NO: Final = "CO1524100773815"

SERVICE_SET_SCHEDULE: Final = "set_schedule"
ATTR_START_TIME: Final = "start_time"
ATTR_END_TIME: Final = "end_time"
ATTR_ENABLED: Final = "enabled"
ATTR_REPEAT: Final = "repeat"
ATTR_CHARGE_NOW: Final = "charge_now"

REPEAT_DAILY: Final = "daily"
REPEAT_ONCE: Final = "once"
REPEAT_TO_CODE: Final = {REPEAT_DAILY: "11", REPEAT_ONCE: "01"}
CODE_TO_REPEAT: Final = {"11": REPEAT_DAILY, "01": REPEAT_ONCE}

CHARGE_TYPE_FULL: Final = "01"
CHARGE_TYPE_TIME_END: Final = "05"
