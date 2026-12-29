"""Unit tests for diagnostics anonymization and config flow password selectors."""

from __future__ import annotations

import ast
from copy import deepcopy
from enum import StrEnum
import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

INTEGRATION_DIR = (
    Path(__file__).resolve().parent.parent
    / "custom_components"
    / "miellec_cloud"
)
PKG_NAME = "_test_miellec_cloud_pkg"


def _fake_async_redact_data(data: Any, to_redact: set[str]) -> Any:
    """Mimic Home Assistant async_redact_data: redact dict values only, not keys."""
    if isinstance(data, dict):
        return {
            key: "**REDACTED**" if key in to_redact else _fake_async_redact_data(value, to_redact)
            for key, value in data.items()
        }
    if isinstance(data, list):
        return [_fake_async_redact_data(item, to_redact) for item in data]
    return data


def _install_ha_stubs(monkeypatch: pytest.MonkeyPatch) -> tuple[ModuleType, type]:
    """Install minimal Home Assistant & voluptuous stubs for isolated testing."""
    # homeassistant package hierarchy
    ha = ModuleType("homeassistant")
    ha_components = ModuleType("homeassistant.components")
    ha_diag = ModuleType("homeassistant.components.diagnostics")
    ha_diag.async_redact_data = _fake_async_redact_data  # type: ignore[attr-defined]

    ha_config_entries = ModuleType("homeassistant.config_entries")

    class ConfigFlow:
        def __init_subclass__(cls, domain: str | None = None, **kwargs: Any) -> None:
            super().__init_subclass__(**kwargs)
            cls.domain = domain

        def async_show_form(
            self,
            *,
            step_id: str,
            data_schema: Any = None,
            errors: dict[str, str] | None = None,
            description_placeholders: dict[str, str] | None = None,
        ) -> dict[str, Any]:
            return {
                "type": "form",
                "step_id": step_id,
                "data_schema": data_schema,
                "errors": errors or {},
                "description_placeholders": description_placeholders or {},
            }

    class OptionsFlow:
        pass

    ha_config_entries.ConfigFlow = ConfigFlow  # type: ignore[attr-defined]
    ha_config_entries.ConfigFlowResult = dict[str, Any]  # type: ignore[attr-defined]
    ha_config_entries.OptionsFlow = OptionsFlow  # type: ignore[attr-defined]

    class Platform(StrEnum):
        SENSOR = "sensor"

    ha_const = ModuleType("homeassistant.const")
    ha_const.CONF_EMAIL = "email"  # type: ignore[attr-defined]
    ha_const.CONF_PASSWORD = "password"  # type: ignore[attr-defined]
    ha_const.Platform = Platform  # type: ignore[attr-defined]

    ha_core = ModuleType("homeassistant.core")
    ha_core.HomeAssistant = Any  # type: ignore[attr-defined]
    ha_core.callback = lambda fn: fn  # type: ignore[attr-defined]

    ha_helpers = ModuleType("homeassistant.helpers")
    ha_aiohttp = ModuleType("homeassistant.helpers.aiohttp_client")
    ha_aiohttp.async_get_clientsession = lambda hass: None  # type: ignore[attr-defined]

    ha_selector = ModuleType("homeassistant.helpers.selector")

    class TextSelectorType(StrEnum):
        TEXT = "text"
        PASSWORD = "password"

    class TextSelectorConfig:
        def __init__(self, *, type: TextSelectorType = TextSelectorType.TEXT, **kwargs: Any) -> None:
            self.type = type
            self.kwargs = kwargs

    class TextSelector:
        def __init__(self, config: TextSelectorConfig | None = None) -> None:
            self.config = config or TextSelectorConfig()

    ha_selector.TextSelector = TextSelector  # type: ignore[attr-defined]
    ha_selector.TextSelectorConfig = TextSelectorConfig  # type: ignore[attr-defined]
    ha_selector.TextSelectorType = TextSelectorType  # type: ignore[attr-defined]

    vol = ModuleType("voluptuous")

    class _Marker:
        def __init__(self, schema: Any, default: Any = None) -> None:
            self.schema = schema
            self.default = default

    class Schema:
        def __init__(self, schema: dict[Any, Any]) -> None:
            self.schema = schema

    vol.Schema = Schema  # type: ignore[attr-defined]
    vol.Required = _Marker  # type: ignore[attr-defined]
    vol.Optional = _Marker  # type: ignore[attr-defined]
    vol.All = lambda *args: args  # type: ignore[attr-defined]
    vol.Coerce = lambda t: t  # type: ignore[attr-defined]
    vol.Range = lambda **kwargs: kwargs  # type: ignore[attr-defined]

    # Fake package for relative imports inside integration modules
    pkg = ModuleType(PKG_NAME)
    pkg.__path__ = [str(INTEGRATION_DIR)]
    pkg.MiellecConfigEntry = Any  # type: ignore[attr-defined]

    stubs = {
        "homeassistant": ha,
        "homeassistant.components": ha_components,
        "homeassistant.components.diagnostics": ha_diag,
        "homeassistant.config_entries": ha_config_entries,
        "homeassistant.const": ha_const,
        "homeassistant.core": ha_core,
        "homeassistant.helpers": ha_helpers,
        "homeassistant.helpers.aiohttp_client": ha_aiohttp,
        "homeassistant.helpers.selector": ha_selector,
        "voluptuous": vol,
        PKG_NAME: pkg,
    }
    for name, mod in stubs.items():
        monkeypatch.setitem(sys.modules, name, mod)

    return ha_selector, TextSelector


def _load_submodule(monkeypatch: pytest.MonkeyPatch, name: str) -> ModuleType:
    """Load an integration submodule under the temporary stub package."""
    full_name = f"{PKG_NAME}.{name}"
    spec = importlib.util.spec_from_file_location(full_name, INTEGRATION_DIR / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, full_name, module)
    spec.loader.exec_module(module)
    return module


@pytest.mark.asyncio
async def test_diagnostics_anonymizes_inverter_serial_keys_without_mutating_original(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_ha_stubs(monkeypatch)
    diagnostics = _load_submodule(monkeypatch, "diagnostics")

    inv_sn_1 = "INVSERIAL000111"
    inv_sn_2 = "INVSERIAL000222"
    meter_sn = "MTRSERIAL999888"
    hp_sn = "HPSERIAL777666"
    ev_sn = "EVSERIAL555444"
    logger_sn = "EMSLOGGER123456"
    email = "owner@example.com"
    password = "super-secret-password"
    mac = "AA:BB:CC:DD:EE:FF"
    ip = "192.0.2.42"
    ssid = "PrivateHomeWiFi"
    bssid = "11:22:33:44:55:66"
    host = "miellec-home-logger"
    site_name = "My Private House"
    site_id = "SITE987654"

    raw_payload: dict[str, Any] = {
        "site_id": site_id,
        "site_name": site_name,
        "devices": [
            {
                "device": {
                    "id": 101,
                    "serial": logger_sn,
                    "mac": mac,
                },
                "json": {
                    "device": {
                        "serial": logger_sn,
                        "mac": mac,
                        "ip": ip,
                        "lastIP": ip,
                        "ssid": ssid,
                        "bssid": bssid,
                        "host": host,
                    },
                    "i": {
                        inv_sn_1: {
                            "kind": "hoymiles_single",
                            "s": inv_sn_1,
                            "adr": 1,
                            "info": {"MachineSerialNumber1": inv_sn_1},
                            "secondLevel": {"PVTotalPower": 2450},
                            "lowVoltageBattery": {"StateOfCharge": 81},
                        },
                        inv_sn_2: {
                            "kind": "deye_hybrid",
                            "s": inv_sn_2,
                            "secondLevel": {"PVTotalPower": 1200},
                        },
                    },
                    "m": {
                        meter_sn: {"power": 300},
                    },
                    "hp": {
                        hp_sn: {"status": 1},
                    },
                    "ev": {
                        ev_sn: {"power": 0},
                    },
                },
            }
        ],
    }
    original_snapshot = deepcopy(raw_payload)

    entry = SimpleNamespace(
        entry_id="entry-1",
        data={"email": email, "password": password},
        options={"scan_interval": 60},
        runtime_data=SimpleNamespace(data=SimpleNamespace(raw_payload=raw_payload)),
    )

    result = await diagnostics.async_get_config_entry_diagnostics(None, entry)

    # Original raw_payload must never be mutated
    assert raw_payload == original_snapshot

    dev_json = result["data"]["devices"][0]["json"]
    assert list(dev_json["i"].keys()) == ["inverter_1", "inverter_2"]
    assert list(dev_json["m"].keys()) == ["meter_1"]
    assert list(dev_json["hp"].keys()) == ["heat_pump_1"]
    assert list(dev_json["ev"].keys()) == ["ev_charger_1"]

    # Non-sensitive telemetry preserved
    assert dev_json["i"]["inverter_1"]["kind"] == "hoymiles_single"
    assert dev_json["i"]["inverter_1"]["secondLevel"]["PVTotalPower"] == 2450
    assert dev_json["i"]["inverter_1"]["lowVoltageBattery"]["StateOfCharge"] == 81
    assert dev_json["i"]["inverter_2"]["kind"] == "deye_hybrid"
    assert dev_json["m"]["meter_1"]["power"] == 300

    # Sensitive values redacted
    assert result["entry"]["data"]["email"] == "**REDACTED**"
    assert result["entry"]["data"]["password"] == "**REDACTED**"
    assert result["data"]["site_id"] == "**REDACTED**"
    assert result["data"]["site_name"] == "**REDACTED**"
    assert dev_json["device"]["host"] == "**REDACTED**"

    # No sensitive string may appear anywhere in serialized output
    serialized = json.dumps(result)
    for secret in (
        inv_sn_1,
        inv_sn_2,
        meter_sn,
        hp_sn,
        ev_sn,
        logger_sn,
        email,
        password,
        mac,
        ip,
        ssid,
        bssid,
        host,
        site_name,
        site_id,
    ):
        assert secret not in serialized, f"Found unredacted value in diagnostics: {secret}"


@pytest.mark.asyncio
async def test_diagnostics_handles_missing_or_empty_data(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_ha_stubs(monkeypatch)
    diagnostics = _load_submodule(monkeypatch, "diagnostics")

    entry_none = SimpleNamespace(
        entry_id="entry-none",
        data={"email": "a@example.com", "password": "pw"},
        options={},
        runtime_data=SimpleNamespace(data=None),
    )
    res_none = await diagnostics.async_get_config_entry_diagnostics(None, entry_none)
    assert res_none["data"] == {}

    entry_empty = SimpleNamespace(
        entry_id="entry-empty",
        data={"email": "a@example.com", "password": "pw"},
        options={},
        runtime_data=SimpleNamespace(
            data=SimpleNamespace(
                raw_payload={"devices": [{"json": {"i": [], "m": []}}]}
            )
        ),
    )
    res_empty = await diagnostics.async_get_config_entry_diagnostics(None, entry_empty)
    assert res_empty["data"]["devices"][0]["json"]["i"] == []
    assert res_empty["data"]["devices"][0]["json"]["m"] == []

    entry_no_devices = SimpleNamespace(
        entry_id="entry-no-devices",
        data={"email": "a@example.com", "password": "pw"},
        options={},
        runtime_data=SimpleNamespace(data=SimpleNamespace(raw_payload={"devices": []})),
    )
    res_no_devices = await diagnostics.async_get_config_entry_diagnostics(None, entry_no_devices)
    assert res_no_devices["data"]["devices"] == []


@pytest.mark.asyncio
async def test_config_flow_uses_password_selector_in_user_and_reauth_steps(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = (INTEGRATION_DIR / "config_flow.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    selector_imports = {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module == "homeassistant.helpers.selector"
        for alias in node.names
    }
    assert {"TextSelector", "TextSelectorConfig", "TextSelectorType"} <= selector_imports

    ha_selector, text_selector_cls = _install_ha_stubs(monkeypatch)
    _load_submodule(monkeypatch, "const")
    _load_submodule(monkeypatch, "api")
    config_flow = _load_submodule(monkeypatch, "config_flow")

    flow = config_flow.MiellecCloudConfigFlow()
    flow.hass = None
    flow._get_reauth_entry = lambda: SimpleNamespace(data={"email": "owner@example.com"})

    user_form = await flow.async_step_user(None)
    reauth_form = await flow.async_step_reauth_confirm(None)

    for form in (user_form, reauth_form):
        schema_map = {marker.schema: validator for marker, validator in form["data_schema"].schema.items()}
        pw_validator = schema_map["password"]
        assert isinstance(pw_validator, text_selector_cls)
        assert pw_validator is not str
        assert pw_validator.config.type == ha_selector.TextSelectorType.PASSWORD


def test_all_integration_python_files_compile() -> None:
    py_files = sorted(INTEGRATION_DIR.glob("*.py"))
    assert py_files
    for py_file in py_files:
        source = py_file.read_text(encoding="utf-8")
        compile(source, str(py_file), "exec")
