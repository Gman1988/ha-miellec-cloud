"""Diagnostics support for Miellec Cloud."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import MiellecConfigEntry

TO_REDACT: set[str] = {
    "email",
    "password",
    "sid",
    "serial",
    "mac",
    "ip",
    "lastIP",
    "ssid",
    "bssid",
    "host",
    "site_id",
    "site_name",
    "cMail",
    "iMail",
    "s",
    "adr",
    "MachineSerialNumber1",
    "MachineSerialNumber2",
    "MachineSerialNumber3",
    "MachineSerialNumber4",
    "MachineSerialNumber5",
}

_SERIAL_KEYED_SECTIONS: dict[str, str] = {
    "i": "inverter",
    "m": "meter",
    "hp": "heat_pump",
    "ev": "ev_charger",
}


def _anonymize_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Return a deep copy of payload with serial-number dictionary keys replaced."""
    sanitized = deepcopy(payload)
    devices = sanitized.get("devices")
    if not isinstance(devices, list):
        return sanitized

    for entry in devices:
        if not isinstance(entry, dict):
            continue
        dev_json = entry.get("json")
        if not isinstance(dev_json, dict):
            continue
        for section_key, prefix in _SERIAL_KEYED_SECTIONS.items():
            section = dev_json.get(section_key)
            if isinstance(section, dict):
                dev_json[section_key] = {
                    f"{prefix}_{idx}": value
                    for idx, value in enumerate(section.values(), start=1)
                }
    return sanitized


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: MiellecConfigEntry
) -> dict[str, Any]:
    """Return redacted diagnostics for a config entry."""
    coordinator = entry.runtime_data
    raw_payload = coordinator.data.raw_payload if coordinator.data else {}
    return {
        "entry": {
            "entry_id": entry.entry_id,
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": dict(entry.options),
        },
        "data": async_redact_data(_anonymize_payload(raw_payload), TO_REDACT),
    }
