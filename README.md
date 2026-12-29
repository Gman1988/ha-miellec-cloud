# Miellec Cloud for Home Assistant

[![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://hacs.xyz/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Unofficial Home Assistant custom integration for **Miellec Cloud** (Miellec EMS C1 / C1 Mini loggers paired with supported hybrid inverters such as Hoymiles, Deye, GoodWe, Sofar, and Solis).

> **Disclaimer:** This is an independent community integration using the unofficial Miellec Cloud API. It is not affiliated with, endorsed by, or supported by Miellec / Mielecki Instytut Technologiczny.

---

## Features / Możliwości

- **UI configuration (`config_flow`)** — no YAML required; supports re-authentication and configurable polling interval (`30–3600s`, default `60s`).
- **Automatic session renewal** — transparently re-authenticates on HTTP `401` and Miellec's HTTP `200` `{"bSessionExpired": 1}` response.
- **Dynamic device discovery** — automatically discovers all EMS loggers and inverters on the account (zero hardcoded serial numbers; supports `lowVoltageBattery`, `highVoltageBattery`, and `battery` sections).
- **Grouped Home Assistant devices** — separates each EMS logger and inverter cleanly via `via_device`.
- **Energy Dashboard ready** — proper `device_class` (`energy`, `power`, `battery`, `voltage`, `current`, `frequency`, `temperature`, `signal_strength`, `duration`) and `state_class` (`measurement`, `total_increasing`).
- **Redacted diagnostics** — strips emails, passwords, session tokens, serial numbers, MACs, Wi-Fi SSID/BSSID, and IP addresses.
- **Translations** — English and Polish (`pl` / `en`).

## Sensors / Encje

| Group | Main sensors (enabled by default) | Optional / diagnostic sensors |
| --- | --- | --- |
| **PV** | Total power, PV1/PV2 power & voltage, PV/PV1/PV2 total energy, daily PV energy | PV3/PV4 power |
| **Grid** | Active power, phase A voltage, frequency, total import/export, daily import/export | Phase A/B/C power, phase B/C voltage |
| **Battery** | SoC, power, current, voltage, max temperature, total charge/discharge, daily charge/discharge | Health (SoH), min temperature, max/min cell voltage |
| **Load & Inverter** | Load power, inverter power, daily load energy | Work status code, radiator temps, ambient temp |
| **Energy flows** | PV→Load, PV→Battery, PV→Grid, Battery→Load, Grid→Load | — |
| **EMS Logger** | — | Wi-Fi RSSI, uptime, last seen age, EMS active mode |

## Energy Dashboard mapping / Panel Energii

- **Electricity grid consumption:** `Grid total import` (`Pobór z sieci całkowity`)
- **Return to grid:** `Grid total export` (`Oddanie do sieci całkowite`)
- **Solar production:** `PV total energy` (`Energia PV całkowita`)
- **Home battery charge:** `Battery total charge` (`Ładowanie baterii całkowite`)
- **Home battery discharge:** `Battery total discharge` (`Rozładowanie baterii całkowite`)

## Installation via HACS / Instalacja przez HACS

1. Open **HACS** and search for **Miellec Cloud**.
2. Click **Download** and restart Home Assistant.
3. Go to **Settings** → **Devices & services** → **Add integration** → **Miellec Cloud**.
4. Enter your Miellec Cloud email, password, and polling interval (default `60s`).

### Custom repository (fallback)

If **Miellec Cloud** does not appear in HACS search yet:

1. Open **HACS** → **Integrations** → menu (`⋮`) → **Custom repositories**.
2. Add `https://github.com/Gman1988/ha-miellec-cloud` with category **Integration**.
3. Download **Miellec Cloud** and restart Home Assistant.

### Manual installation

Copy `custom_components/miellec_cloud` into your Home Assistant `/config/custom_components/` directory and restart Home Assistant.

## Development & Tests

```bash
pip install aiohttp pytest pytest-asyncio
pytest
```

## License

MIT — see [LICENSE](LICENSE).
