"""DataUpdateCoordinator for Miellec Cloud."""

from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    MiellecAccountData,
    MiellecApiError,
    MiellecAuthError,
    MiellecCloudClient,
    MiellecConnectionError,
    parse_devices_payload,
)
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


class MiellecDataUpdateCoordinator(DataUpdateCoordinator[MiellecAccountData]):
    """Coordinate polling updates from Miellec Cloud."""

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: ConfigEntry,
        client: MiellecCloudClient,
        scan_interval: int,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=f"{DOMAIN}_{config_entry.entry_id}",
            update_interval=timedelta(seconds=scan_interval),
        )
        self.client = client

    async def _async_update_data(self) -> MiellecAccountData:
        """Fetch and parse latest telemetry from Miellec Cloud."""
        try:
            payload = await self.client.async_get_devices()
            return parse_devices_payload(payload)
        except MiellecAuthError as err:
            raise ConfigEntryAuthFailed(
                "Authentication with Miellec Cloud failed; please re-authenticate."
            ) from err
        except (MiellecConnectionError, MiellecApiError) as err:
            raise UpdateFailed(f"Error communicating with Miellec Cloud: {err}") from err
