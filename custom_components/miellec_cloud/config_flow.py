"""Config flow for Miellec Cloud integration."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    MiellecApiError,
    MiellecAuthError,
    MiellecCloudClient,
    MiellecConnectionError,
)
from .const import (
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TIMEOUT,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)


def _scan_interval_validator(default: int = DEFAULT_SCAN_INTERVAL) -> vol.All:
    """Return validator for polling interval."""
    return vol.All(vol.Coerce(int), vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL))


class MiellecCloudConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Miellec Cloud."""

    VERSION = 1

    async def _async_validate_credentials(self, email: str, password: str) -> str | None:
        """Validate credentials against Miellec Cloud; return error key or None."""
        client = MiellecCloudClient(
            session=async_get_clientsession(self.hass),
            email=email,
            password=password,
            timeout=DEFAULT_TIMEOUT,
        )
        try:
            await client.async_login()
            await client.async_get_devices()
        except MiellecAuthError:
            return "invalid_auth"
        except MiellecConnectionError:
            return "cannot_connect"
        except MiellecApiError:
            return "cannot_connect"
        except Exception:
            _LOGGER.exception("Unexpected exception during Miellec Cloud validation")
            return "unknown"
        return None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial user setup step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            email = user_input[CONF_EMAIL].strip().lower()
            password = user_input[CONF_PASSWORD]
            scan_interval = int(user_input.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))

            await self.async_set_unique_id(email)
            self._abort_if_unique_id_configured()

            error = await self._async_validate_credentials(email, password)
            if error is None:
                return self.async_create_entry(
                    title=f"Miellec Cloud ({email})",
                    data={CONF_EMAIL: email, CONF_PASSWORD: password},
                    options={CONF_SCAN_INTERVAL: scan_interval},
                )
            errors["base"] = error

        schema = vol.Schema(
            {
                vol.Required(CONF_EMAIL): str,
                vol.Required(CONF_PASSWORD): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.PASSWORD)
                ),
                vol.Optional(
                    CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL
                ): _scan_interval_validator(),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle re-authentication when credentials become invalid."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm updated credentials for an existing entry."""
        errors: dict[str, str] = {}
        reauth_entry = self._get_reauth_entry()
        email = reauth_entry.data[CONF_EMAIL]

        if user_input is not None:
            password = user_input[CONF_PASSWORD]
            error = await self._async_validate_credentials(email, password)
            if error is None:
                return self.async_update_reload_and_abort(
                    reauth_entry,
                    data_updates={CONF_PASSWORD: password},
                )
            errors["base"] = error

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_PASSWORD): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.PASSWORD)
                    )
                }
            ),
            description_placeholders={"email": email},
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: Any) -> MiellecOptionsFlowHandler:
        """Return the options flow handler."""
        return MiellecOptionsFlowHandler()


class MiellecOptionsFlowHandler(OptionsFlow):
    """Handle options for Miellec Cloud."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage integration options."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        current_interval = int(
            self.config_entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        )
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_SCAN_INTERVAL, default=current_interval
                    ): _scan_interval_validator(current_interval),
                }
            ),
        )
