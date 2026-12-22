"""Unit tests for multi-inverter parsing and edge cases."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

API_PATH = (
    Path(__file__).resolve().parent.parent
    / "custom_components"
    / "miellec_cloud"
    / "api.py"
)
_SPEC = importlib.util.spec_from_file_location("miellec_api_ext", API_PATH)
assert _SPEC and _SPEC.loader
miellec_api = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = miellec_api
_SPEC.loader.exec_module(miellec_api)


def test_parse_multi_inverter_and_hv_battery_fallback() -> None:
    payload = {
        "devices": [
            {
                "device": {"id": 202, "serial": "EMS999888777"},
                "json": {
                    "firmware": {"version": 7},
                    "device": {"rssi": -55, "uptime": 500},
                    "i": {
                        "200000000001": {
                            "kind": "deye_hybrid",
                            "highVoltageBattery": {"StateOfCharge": 64},
                        },
                        "200000000002": {
                            "kind": "sofarsolar_three",
                            "battery": {"StateOfCharge": 41},
                        },
                    },
                },
            }
        ]
    }
    parsed = miellec_api.parse_devices_payload(payload)
    assert len(parsed.loggers) == 1
    assert len(parsed.inverters) == 2
    assert parsed.inverters["200000000001"].brand_label == "Deye"
    assert parsed.inverters["200000000001"].battery["StateOfCharge"] == 64
    assert parsed.inverters["200000000002"].battery["StateOfCharge"] == 41


def test_parse_handles_missing_optional_sections() -> None:
    payload = {
        "devices": [
            {
                "device": {"id": 303},
                "json": {"i": {"300000000001": {}}},
            }
        ]
    }
    parsed = miellec_api.parse_devices_payload(payload)
    logger = parsed.loggers["303"]
    inv = parsed.inverters["300000000001"]
    assert logger.rssi is None
    assert logger.firmware_version is None
    assert logger.short_id == "303"
    assert inv.brand_label == "Inverter"
    assert inv.battery == {}


def test_parse_rejects_missing_devices_list() -> None:
    with pytest.raises(miellec_api.MiellecApiError):
        miellec_api.parse_devices_payload({"error": "unexpected"})
