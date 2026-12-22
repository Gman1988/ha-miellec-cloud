"""Async API client and payload parser for Miellec Cloud."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any

import aiohttp

API_BASE_URL = "https://api.miellec.com/api2"
LOGIN_ENDPOINT = f"{API_BASE_URL}/login.php"
DEVICES_ENDPOINT = f"{API_BASE_URL}/devices.php"
DEFAULT_TIMEOUT = 15


class MiellecApiError(Exception):
    """Base exception for Miellec Cloud API errors."""


class MiellecAuthError(MiellecApiError):
    """Authentication failed or session could not be re-established."""


class MiellecConnectionError(MiellecApiError):
    """Network, timeout, or upstream server error."""


@dataclass(frozen=True)
class MiellecInverterData:
    """Normalized snapshot of a single inverter reported by a Miellec logger."""

    serial: str
    logger_id: str
    kind: str
    info: dict[str, Any] = field(default_factory=dict)
    second_level: dict[str, Any] = field(default_factory=dict)
    pv: dict[str, Any] = field(default_factory=dict)
    grid: dict[str, Any] = field(default_factory=dict)
    battery: dict[str, Any] = field(default_factory=dict)
    load: dict[str, Any] = field(default_factory=dict)
    flow: dict[str, Any] = field(default_factory=dict)
    additional: dict[str, Any] = field(default_factory=dict)
    meter: dict[str, Any] = field(default_factory=dict)
    generator: dict[str, Any] = field(default_factory=dict)

    @property
    def brand_label(self) -> str:
        """Infer inverter brand label from Miellec's kind field."""
        if not self.kind:
            return "Inverter"
        prefix = self.kind.split("_", 1)[0].strip()
        return prefix.capitalize() if prefix else "Inverter"

    @property
    def short_serial(self) -> str:
        """Return short trailing identifier suitable for display names."""
        return self.serial[-6:] if len(self.serial) > 6 else self.serial


@dataclass(frozen=True)
class MiellecLoggerData:
    """Normalized snapshot of a Miellec EMS logger (e.g. C1 Mini)."""

    logger_id: str
    serial: str
    firmware_version: str | None
    build_date: str | None
    rssi: int | None
    uptime: int | None
    last_seen_seconds_ago: int | None
    active_choice: str | None
    programs_ai: bool | None
    programs_enabled: bool | None
    inverters: list[MiellecInverterData] = field(default_factory=list)

    @property
    def short_id(self) -> str:
        """Return short display identifier for this logger."""
        if self.serial:
            return self.serial[-6:] if len(self.serial) > 6 else self.serial
        return self.logger_id


@dataclass(frozen=True)
class MiellecAccountData:
    """Top-level parsed response for a Miellec Cloud account."""

    loggers: dict[str, MiellecLoggerData]
    inverters: dict[str, MiellecInverterData]
    raw_payload: dict[str, Any] = field(default_factory=dict)


def _as_dict(value: Any) -> dict[str, Any]:
    """Return value if it is a dict, else an empty dict."""
    return value if isinstance(value, dict) else {}


def _to_int(value: Any) -> int | None:
    """Safely convert a value to int, returning None on invalid input."""
    if value is None or isinstance(value, bool) or value == "":
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _extract_battery(inv_raw: dict[str, Any]) -> dict[str, Any]:
    """Extract battery telemetry across LV, HV, and generic payload keys."""
    for key in ("lowVoltageBattery", "highVoltageBattery", "battery"):
        candidate = inv_raw.get(key)
        if isinstance(candidate, dict) and candidate:
            return candidate
    return {}


def _is_session_expired_payload(payload: Any) -> bool:
    """Return True when Miellec signals an expired session inside an HTTP 200 body."""
    if not isinstance(payload, dict):
        return False
    if payload.get("bSessionExpired") in (1, True, "1"):
        return True
    err = str(payload.get("error", "")).lower()
    return "session expired" in err


def parse_devices_payload(payload: dict[str, Any]) -> MiellecAccountData:
    """Parse raw /api2/devices.php JSON into typed logger and inverter structures."""
    if not isinstance(payload, dict):
        raise MiellecApiError("Unexpected response format from Miellec Cloud API")

    devices = payload.get("devices")
    if not isinstance(devices, list):
        raise MiellecApiError("Missing 'devices' list in Miellec Cloud response")

    loggers: dict[str, MiellecLoggerData] = {}
    inverters: dict[str, MiellecInverterData] = {}

    for raw_entry in devices:
        if not isinstance(raw_entry, dict):
            continue

        dev_meta = _as_dict(raw_entry.get("device"))
        dev_json = _as_dict(raw_entry.get("json"))
        logger_hw = _as_dict(dev_json.get("device"))
        fw = _as_dict(dev_json.get("firmware"))

        raw_id = dev_meta.get("id")
        logger_serial = str(dev_meta.get("serial") or logger_hw.get("serial") or "").strip()
        logger_id = str(raw_id) if raw_id is not None else logger_serial
        if not logger_id:
            continue

        fw_ver = fw.get("version")
        build_date = fw.get("build_date") or dev_meta.get("build")
        fw_str = (
            f"v{fw_ver} ({build_date})"
            if fw_ver is not None and build_date
            else (str(fw_ver) if fw_ver is not None else (str(build_date) if build_date else None))
        )

        logger_inverters: list[MiellecInverterData] = []
        raw_invs = _as_dict(dev_json.get("i"))
        for inv_key, inv_val in raw_invs.items():
            if not isinstance(inv_val, dict):
                continue
            inv_serial = str(inv_key or inv_val.get("s") or "").strip()
            if not inv_serial:
                continue
            inv_data = MiellecInverterData(
                serial=inv_serial,
                logger_id=logger_id,
                kind=str(inv_val.get("kind") or "").strip(),
                info=_as_dict(inv_val.get("info")),
                second_level=_as_dict(inv_val.get("secondLevel")),
                pv=_as_dict(inv_val.get("pv")),
                grid=_as_dict(inv_val.get("grid")),
                battery=_extract_battery(inv_val),
                load=_as_dict(inv_val.get("load")),
                flow=_as_dict(inv_val.get("flow")),
                additional=_as_dict(inv_val.get("additional")),
                meter=_as_dict(inv_val.get("meter")),
                generator=_as_dict(inv_val.get("generator")),
            )
            logger_inverters.append(inv_data)
            inverters[inv_serial] = inv_data

        loggers[logger_id] = MiellecLoggerData(
            logger_id=logger_id,
            serial=logger_serial,
            firmware_version=fw_str,
            build_date=str(build_date) if build_date else None,
            rssi=_to_int(logger_hw.get("rssi")),
            uptime=_to_int(logger_hw.get("uptime")),
            last_seen_seconds_ago=_to_int(dev_meta.get("last_seen_seconds_ago")),
            active_choice=str(dev_meta["activeChoice"]) if dev_meta.get("activeChoice") is not None else None,
            programs_ai=bool(dev_meta["bProgramsAI"]) if "bProgramsAI" in dev_meta and dev_meta["bProgramsAI"] is not None else None,
            programs_enabled=(
                bool(dev_meta["bProgramsEnabled"])
                if "bProgramsEnabled" in dev_meta and dev_meta["bProgramsEnabled"] is not None
                else None
            ),
            inverters=logger_inverters,
        )

    return MiellecAccountData(
        loggers=loggers,
        inverters=inverters,
        raw_payload=payload,
    )


class MiellecCloudClient:
    """Async HTTP client for the unofficial Miellec Cloud API."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        email: str,
        password: str,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> None:
        """Initialize the API client."""
        self._session = session
        self._email = email
        self._password = password
        self._timeout = aiohttp.ClientTimeout(total=timeout)
        self._sid: str | None = None

    async def async_login(self) -> str:
        """Authenticate against Miellec Cloud and store the session token."""
        try:
            async with self._session.post(
                LOGIN_ENDPOINT,
                json={"email": self._email, "password": self._password},
                headers={"Content-Type": "application/json"},
                timeout=self._timeout,
            ) as response:
                if response.status in (400, 401, 403):
                    raise MiellecAuthError("Invalid email or password")
                if response.status >= 500:
                    raise MiellecConnectionError(f"Miellec Cloud server error (HTTP {response.status})")
                if response.status != 200:
                    raise MiellecApiError(f"Unexpected login response (HTTP {response.status})")
                try:
                    data = await response.json(content_type=None)
                except (ValueError, aiohttp.ContentTypeError) as err:
                    raise MiellecConnectionError("Invalid JSON received during login") from err
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise MiellecConnectionError(f"Failed to connect to Miellec Cloud: {err}") from err

        sid = data.get("sid") if isinstance(data, dict) else None
        if not sid or not isinstance(sid, str):
            raise MiellecAuthError("Login succeeded without a valid session token")

        self._sid = sid
        return sid

    async def _async_fetch_devices_once(self) -> tuple[int, Any]:
        """Execute a single POST request to /api2/devices.php."""
        assert self._sid is not None
        try:
            async with self._session.post(
                DEVICES_ENDPOINT,
                json={},
                headers={
                    "Authorization": f"Bearer {self._sid}",
                    "Content-Type": "application/json",
                },
                timeout=self._timeout,
            ) as response:
                if response.status == 401:
                    return 401, {}
                if response.status >= 500:
                    raise MiellecConnectionError(f"Miellec Cloud server error (HTTP {response.status})")
                if response.status != 200:
                    raise MiellecApiError(f"Unexpected devices response (HTTP {response.status})")
                try:
                    data = await response.json(content_type=None)
                except (ValueError, aiohttp.ContentTypeError) as err:
                    raise MiellecConnectionError("Invalid JSON received from devices endpoint") from err
                return response.status, data
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise MiellecConnectionError(f"Failed to fetch devices from Miellec Cloud: {err}") from err

    async def async_get_devices(self) -> dict[str, Any]:
        """Fetch raw devices payload, re-authenticating once on expired session."""
        if not self._sid:
            await self.async_login()

        status, data = await self._async_fetch_devices_once()
        if status == 401 or _is_session_expired_payload(data):
            self._sid = None
            await self.async_login()
            status, data = await self._async_fetch_devices_once()
            if status == 401 or _is_session_expired_payload(data):
                raise MiellecAuthError("Session expired immediately after re-authentication")

        if not isinstance(data, dict) or not isinstance(data.get("devices"), list):
            raise MiellecApiError("Missing 'devices' list in Miellec Cloud response")

        return data
