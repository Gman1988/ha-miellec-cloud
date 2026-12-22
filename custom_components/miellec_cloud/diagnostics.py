"""Diagnostics support for Miellec Cloud."""

from __future__ import annotations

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
        "data": async_redact_data(raw_payload, TO_REDACT),
    }
