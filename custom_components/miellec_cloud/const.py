"""Constants for the Miellec Cloud integration."""

from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "miellec_cloud"

API_BASE_URL = "https://api.miellec.com/api2"
LOGIN_ENDPOINT = f"{API_BASE_URL}/login.php"
DEVICES_ENDPOINT = f"{API_BASE_URL}/devices.php"

CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_SCAN_INTERVAL = 60
MIN_SCAN_INTERVAL = 30
MAX_SCAN_INTERVAL = 3600
DEFAULT_TIMEOUT = 15

PLATFORMS: list[Platform] = [Platform.SENSOR]

# Optional mappings from raw vendor numeric codes to human-readable strings.
# Unknown codes gracefully fall back to str(code).
SYSTEM_WORK_STATUS_MAP: dict[int, str] = {}
BATTERY_WORK_STATUS_MAP: dict[int, str] = {}
