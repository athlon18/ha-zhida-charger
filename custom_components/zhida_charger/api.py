"""Async API client for the Zhida cloud service."""

from __future__ import annotations

import base64
import json
import logging
import time
from collections.abc import Callable
from typing import Any

import aiohttp
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from .const import (
    API_BASE_URL,
    API_TIMEOUT,
    CHARGE_TYPE_FULL,
    CHARGE_TYPE_TIME_END,
    DEFAULT_CORP_NO,
    REPEAT_TO_CODE,
)

_LOGGER = logging.getLogger(__name__)

AES_KEY = b"WXZhidaCX_V1.0.0"[:16].ljust(16, b"0")
AES_IV = b"20180101Abcdefg!"[:16].ljust(16, b"0")


class ZhidaError(Exception):
    """Base error for the Zhida cloud API."""


class ZhidaAuthError(ZhidaError):
    """Authentication or token error."""


class ZhidaConnectionError(ZhidaError):
    """Network or protocol error."""


def _encrypt_password(password: str) -> str:
    """Encrypt a password the same way as the official mobile application."""
    raw = password.encode("utf-8")
    pad = 16 - (len(raw) % 16)
    raw += bytes([pad]) * pad
    encryptor = Cipher(algorithms.AES(AES_KEY), modes.CBC(AES_IV)).encryptor()
    encrypted = encryptor.update(raw) + encryptor.finalize()
    return encrypted.hex().upper()


def _decode_exp(token: str) -> float | None:
    """Return the JWT expiry timestamp in seconds, if it can be decoded."""
    try:
        value = token.strip()
        if value.upper().startswith(("ZD ", "BEARER ")):
            value = value.split(" ", 1)[1].strip()
        payload = value.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        data = json.loads(base64.urlsafe_b64decode(payload.encode("ascii")))
        exp = data.get("exp")
        return float(exp) if exp is not None else None
    except Exception:  # noqa: BLE001 - token format is not guaranteed
        return None


class ZhidaApi:
    """Minimal async client for a single Zhida charger."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        *,
        phone: str,
        password: str,
        corp_no: str = DEFAULT_CORP_NO,
        pile_code: str | None = None,
        token: str | None = None,
        on_token_update: Callable[[str], None] | None = None,
    ) -> None:
        self._session = session
        self.phone = phone
        self._password = password
        self.corp_no = corp_no or DEFAULT_CORP_NO
        self.pile_code = pile_code
        self._token = (token or "").strip()
        self._on_token_update = on_token_update

    @property
    def token(self) -> str:
        """Return the current bearer token value without the ZD prefix."""
        return self._token

    @property
    def token_expiry(self) -> float | None:
        """Return the JWT expiry timestamp in seconds."""
        return _decode_exp(self._token) if self._token else None

    def update_credentials(
        self,
        *,
        phone: str | None = None,
        password: str | None = None,
        corp_no: str | None = None,
    ) -> None:
        """Update credentials used for automatic re-login."""
        if phone is not None:
            self.phone = phone
        if password is not None:
            self._password = password
        if corp_no:
            self.corp_no = corp_no

    def _set_token(self, value: str | None) -> None:
        if not value:
            return
        token = value.strip()
        if token.upper().startswith(("ZD ", "BEARER ")):
            token = token.split(" ", 1)[1].strip()
        if not token or token == self._token:
            return
        self._token = token
        if self._on_token_update is not None:
            try:
                self._on_token_update(token)
            except Exception:  # noqa: BLE001 - persistence must not break API calls
                _LOGGER.exception("Unable to persist refreshed Zhida token")

    def _headers(self, *, auth: bool) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "okhttp/4.8.1",
            "Accept-Encoding": "identity",
        }
        if auth:
            token = self._token.strip()
            if token.upper().startswith("ZD "):
                token = token[3:].strip()
            headers["Authorization"] = f"ZD {token}"
        return headers

    async def async_login(self) -> str:
        """Log in with the saved account password and store the returned token."""
        body = {
            "corpNo": self.corp_no,
            "userPhone": self.phone,
            "userPassword": _encrypt_password(self._password),
            "loginType": "SZAPP",
        }
        headers = self._headers(auth=False)
        try:
            async with self._session.post(
                f"{API_BASE_URL}/api/login",
                json=body,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=API_TIMEOUT),
            ) as response:
                raw_text = await response.text()
                try:
                    payload = json.loads(raw_text)
                except json.JSONDecodeError as err:
                    raise ZhidaConnectionError(
                        f"Login response is not JSON (HTTP {response.status})"
                    ) from err

                if response.status >= 400 or payload.get("status") not in (200, None):
                    message = (
                        payload.get("msg")
                        or payload.get("message")
                        or payload.get("error")
                        or f"HTTP {response.status}"
                    )
                    raise ZhidaAuthError(str(message))

                data = payload.get("data") if isinstance(payload, dict) else None
                token = None
                if isinstance(data, dict):
                    token = data.get("accessToken") or data.get("token")
                    if data.get("corpNo"):
                        self.corp_no = str(data["corpNo"])
                if not token:
                    token = response.headers.get("Authorization")
                if not token:
                    raise ZhidaAuthError("Login succeeded but no token was returned")
                self._set_token(str(token))
                return self._token
        except ZhidaError:
            raise
        except aiohttp.ClientError as err:
            raise ZhidaConnectionError(f"Unable to reach Zhida cloud: {err}") from err
        except TimeoutError as err:
            raise ZhidaConnectionError("Timed out while logging in to Zhida cloud") from err

    async def _ensure_token(self) -> None:
        expiry = self.token_expiry
        if not self._token or (expiry is not None and expiry - time.time() < 3600):
            await self.async_login()

    async def _raw_request(
        self,
        path: str,
        body: dict[str, Any],
        *,
        auth: bool = True,
        retry: bool = True,
        timeout: int = API_TIMEOUT,
    ) -> tuple[int, dict[str, Any]]:
        if auth:
            await self._ensure_token()

        headers = self._headers(auth=auth)
        try:
            async with self._session.post(
                f"{API_BASE_URL}{path}",
                json=body,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=timeout),
            ) as response:
                self._set_token(response.headers.get("Authorization"))
                raw_text = await response.text()
                try:
                    payload = json.loads(raw_text)
                except json.JSONDecodeError as err:
                    raise ZhidaConnectionError(
                        f"Zhida API returned non-JSON (HTTP {response.status})"
                    ) from err

                status = int(payload.get("status") or response.status)
                if response.status >= 400 or (status != 200 and payload.get("success") is not True):
                    message = (
                        payload.get("msg")
                        or payload.get("message")
                        or payload.get("error")
                        or f"HTTP {response.status}"
                    )
                    message = str(message)
                    if auth and retry and (
                        response.status in (401, 403)
                        or any(word in message for word in ("登录", "token", "过期", "失效", "重新"))
                    ):
                        await self.async_login()
                        return await self._raw_request(
                            path, body, auth=auth, retry=False, timeout=timeout
                        )
                    raise ZhidaError(message)

                return response.status, payload
        except ZhidaError:
            raise
        except aiohttp.ClientError as err:
            raise ZhidaConnectionError(f"Unable to reach Zhida cloud: {err}") from err
        except TimeoutError as err:
            raise ZhidaConnectionError("Timed out while calling Zhida cloud") from err

    @staticmethod
    def _unwrap(payload: dict[str, Any]) -> Any:
        if payload.get("status") == 200 or payload.get("success") is True:
            return payload.get("data")
        raise ZhidaError(
            str(payload.get("msg") or payload.get("message") or payload.get("error") or "Unknown error")
        )

    async def async_get_piles(self) -> list[dict[str, str]]:
        """Return the list of chargers bound to the account."""
        _, payload = await self._raw_request(
            "/api/d1/app/custpile/page",
            {"corpNo": self.corp_no, "pageSize": "100", "pageNum": "0"},
        )
        data = self._unwrap(payload) or {}
        content = data.get("content") if isinstance(data, dict) else data
        if not isinstance(content, list):
            return []
        piles: list[dict[str, str]] = []
        for item in content:
            if not isinstance(item, dict):
                continue
            code = item.get("pileCode")
            if not code:
                continue
            piles.append(
                {
                    "pile_code": str(code),
                    "pile_name": str(item.get("pileName") or code),
                    "corp_no": str(item.get("corpNo") or self.corp_no),
                }
            )
        return piles

    async def async_get_pile(self) -> dict[str, Any]:
        """Fetch the latest telemetry and reservation settings."""
        if not self.pile_code:
            raise ZhidaError("No charger is selected")
        _, payload = await self._raw_request(
            "/api/d1/app/custpile/pileInfo",
            {"corpNo": self.corp_no, "pileCode": self.pile_code},
        )
        data = self._unwrap(payload)
        if not isinstance(data, dict):
            raise ZhidaConnectionError("Unexpected charger status payload")
        return data

    async def async_start_charging(self) -> None:
        body = {
            "corpNo": self.corp_no,
            "port": "1",
            "pileCode": self.pile_code,
            "pileType": "01",
            "versionFlag": "5",
            "chargeMode": "1",
            "source": "02",
        }
        _, payload = await self._raw_request("/api/d1/app/ota/chargeon", body)
        self._unwrap(payload)

    async def async_stop_charging(self) -> None:
        body = {
            "corpNo": self.corp_no,
            "port": "1",
            "pileCode": self.pile_code,
            "pileType": "01",
            "versionFlag": "5",
        }
        _, payload = await self._raw_request("/api/d1/app/ota/chargeoff", body)
        self._unwrap(payload)

    async def async_set_schedule(
        self,
        *,
        start_time: str,
        end_time: str,
        enabled: bool = True,
        repeat: str = "daily",
        charge_now: bool = False,
    ) -> str | None:
        """Create or update the charging reservation.

        Returns a non-fatal server note when the server reports a business
        warning (for example, the cable is not plugged in) but the reservation
        was still persisted.
        """
        repeat_code = REPEAT_TO_CODE.get(str(repeat), "11")
        end_value = "00:00" if end_time in ("", "24:00") else end_time
        charge_type = CHARGE_TYPE_FULL if end_value == "00:00" else CHARGE_TYPE_TIME_END
        body = {
            "corpNo": self.corp_no,
            "pileCode": self.pile_code,
            "gunPort": "1",
            "startChargeTime": start_time,
            "endChargeTime": end_value,
            "chargeTypeCode": charge_type,
            "repeatTypeCode": repeat_code,
            "onOff": "ON" if enabled else "OFF",
            "chargeNow": "ON" if charge_now else "OFF",
        }

        note: str | None = None
        try:
            _, payload = await self._raw_request("/api/d1/app/bookcharge/edit", body)
            self._unwrap(payload)
        except ZhidaError as err:
            note = str(err)

        latest = await self.async_get_pile()
        reservation_on = str(latest.get("onOff") or "").upper() == "ON"
        saved = reservation_on == enabled
        if enabled:
            saved = saved and str(latest.get("startChargeTime") or "") == str(start_time)
        if saved:
            return note
        if note:
            raise ZhidaError(note)
        raise ZhidaError("The reservation change was not persisted by the server")
