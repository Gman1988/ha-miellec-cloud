"""Unit tests for Miellec Cloud API client and parser."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest

# Import api.py directly so tests run without requiring the full homeassistant package.
API_PATH = (
    Path(__file__).resolve().parent.parent
    / "custom_components"
    / "miellec_cloud"
    / "api.py"
)
_SPEC = importlib.util.spec_from_file_location("miellec_api", API_PATH)
assert _SPEC and _SPEC.loader
miellec_api = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = miellec_api
_SPEC.loader.exec_module(miellec_api)


SAMPLE_PAYLOAD: dict[str, Any] = {
    "devices": [
        {
            "device": {
                "id": 101,
                "serial": "EMS000000123",
                "mac": "AA:BB:CC:DD:EE:FF",
                "build": "2026-09-09 09:08:53",
                "last_seen_seconds_ago": 3,
                "activeChoice": "ai",
                "bProgramsAI": True,
                "bProgramsEnabled": False,
            },
            "json": {
                "firmware": {"version": 5, "build_date": "2026-09-09"},
                "device": {"rssi": -61, "uptime": 12345, "serial": "EMS000000123"},
                "i": {
                    "100000000001": {
                        "kind": "hoymiles_single",
                        "s": "100000000001",
                        "info": {
                            "RadiatorTemperature": 41,
                            "BatteryRadiatorTemperature": 45,
                            "AmbientTemperature": 38,
                        },
                        "secondLevel": {
                            "SystemWorkStatus": 3,
                            "PVTotalPower": 2500,
                            "InvActivePower": 1200,
                            "LoadActivePower": 900,
                        },
                        "pv": {
                            "Power1": 1400,
                            "Power2": 1100,
                            "Voltage1": 310.5,
                            "Voltage2": 295.0,
                            "TotalEnergy": 125.4,
                            "PV1EnergyTotal": 70.1,
                            "PV2EnergyTotal": 55.3,
                        },
                        "grid": {
                            "VoltageA": 234.5,
                            "VoltageB": 233.2,
                            "VoltageC": 235.1,
                            "Frequency": 50.01,
                            "TotalActivePower": -300,
                            "TotalBuy": 200.5,
                            "TotalSell": 45.2,
                        },
                        "lowVoltageBattery": {
                            "StateOfCharge": 82,
                            "power1": -1300,
                            "current1": -24.5,
                            "VoltageDC": 53.1,
                            "BatteryHealth": 100,
                            "CellTempHigh": 23,
                            "CellTempLow": 21,
                            "CellMaxVoltage": 3.32,
                            "CellMinVoltage": 3.31,
                            "totalCharge": 110.0,
                            "totalDischarge": 88.5,
                        },
                        "load": {"ActivePower": 900},
                        "flow": {
                            "PvToBatPower": 1300,
                            "PvToLoadPower": 900,
                            "PvToGridPower": 300,
                            "LoadFromBatPower": 0,
                            "LoadFromGridPower": 0,
                        },
                        "additional": {
                            "DailyTotalPVPower": 12.6,
                            "DailyGridBuyPower": 4.2,
                            "DailyGridSellPower": 1.5,
                            "DailyLoadPower": 8.4,
                            "DailyBatteryCharge": 6.0,
                            "DailyBatteryDischarge": 2.1,
                        },
                    }
                },
            },
        }
    ]
}


class FakeResponse:
    """Minimal aiohttp response context manager fake."""

    def __init__(self, status: int, body: Any) -> None:
        self.status = status
        self._body = body

    async def json(self, content_type: str | None = None) -> Any:
        return self._body

    async def __aenter__(self) -> FakeResponse:
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None


class FakeSession:
    """Scriptable aiohttp ClientSession fake."""

    def __init__(self, responses: list[FakeResponse]) -> None:
        self._responses = list(responses)
        self.calls: list[tuple[str, dict[str, Any], dict[str, str]]] = []

    def post(
        self,
        url: str,
        json: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        timeout: Any = None,
    ) -> FakeResponse:
        self.calls.append((url, json or {}, headers or {}))
        return self._responses.pop(0)


@pytest.mark.asyncio
async def test_login_success() -> None:
    session = FakeSession([FakeResponse(200, {"sid": "fake-session-token"})])
    client = miellec_api.MiellecCloudClient(session, "user@example.com", "secret")
    sid = await client.async_login()
    assert sid == "fake-session-token"
    assert session.calls[0][0].endswith("/login.php")


@pytest.mark.asyncio
async def test_login_invalid_credentials_http_400() -> None:
    session = FakeSession([FakeResponse(400, {"error": "Invalid credentials"})])
    client = miellec_api.MiellecCloudClient(session, "user@example.com", "wrong")
    with pytest.raises(miellec_api.MiellecAuthError):
        await client.async_login()


@pytest.mark.asyncio
async def test_get_devices_relogins_on_http_200_session_expired() -> None:
    session = FakeSession(
        [
            FakeResponse(200, {"sid": "old-sid"}),
            FakeResponse(200, {"error": "Session expired", "bSessionExpired": 1}),
            FakeResponse(200, {"sid": "fresh-sid"}),
            FakeResponse(200, SAMPLE_PAYLOAD),
        ]
    )
    client = miellec_api.MiellecCloudClient(session, "user@example.com", "secret")
    data = await client.async_get_devices()
    assert len(data["devices"]) == 1
    assert len(session.calls) == 4
    assert session.calls[3][2]["Authorization"] == "Bearer fresh-sid"


@pytest.mark.asyncio
async def test_get_devices_relogins_on_http_401() -> None:
    session = FakeSession(
        [
            FakeResponse(200, {"sid": "old-sid"}),
            FakeResponse(401, {}),
            FakeResponse(200, {"sid": "fresh-sid"}),
            FakeResponse(200, SAMPLE_PAYLOAD),
        ]
    )
    client = miellec_api.MiellecCloudClient(session, "user@example.com", "secret")
    data = await client.async_get_devices()
    assert len(data["devices"]) == 1
    assert session.calls[3][2]["Authorization"] == "Bearer fresh-sid"


@pytest.mark.asyncio
async def test_get_devices_raises_auth_error_if_relogin_still_expired() -> None:
    session = FakeSession(
        [
            FakeResponse(200, {"sid": "old-sid"}),
            FakeResponse(200, {"error": "Session expired", "bSessionExpired": 1}),
            FakeResponse(200, {"sid": "still-bad"}),
            FakeResponse(200, {"error": "Session expired", "bSessionExpired": 1}),
        ]
    )
    client = miellec_api.MiellecCloudClient(session, "user@example.com", "secret")
    with pytest.raises(miellec_api.MiellecAuthError):
        await client.async_get_devices()


def test_parse_devices_payload_basic() -> None:
    parsed = miellec_api.parse_devices_payload(SAMPLE_PAYLOAD)
    assert "101" in parsed.loggers
    assert "100000000001" in parsed.inverters

    logger = parsed.loggers["101"]
    assert logger.rssi == -61
    assert logger.uptime == 12345
    assert logger.firmware_version == "v5 (2026-09-09)"
    assert logger.active_choice == "ai"

    inv = parsed.inverters["100000000001"]
    assert inv.brand_label == "Hoymiles"
    assert inv.short_serial == "000001"
    assert inv.battery["StateOfCharge"] == 82
    assert inv.pv["TotalEnergy"] == 125.4
    assert inv.flow["PvToBatPower"] == 1300
