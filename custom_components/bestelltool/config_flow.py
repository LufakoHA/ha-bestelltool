"""Config and options flow for the Bestelltool integration."""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urlsplit

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    BestelltoolApiClient,
    BestelltoolApiError,
    BestelltoolAuthError,
    BestelltoolConnectionError,
    normalize_base_url,
)
from .const import CONF_TOKEN, CONF_URL, DOMAIN, NAME

_LOGGER = logging.getLogger(__name__)


def _url_schema(default_url: str | None = None, default_token: str | None = None) -> vol.Schema:
    """Build the URL and token form schema."""
    url_field: Any = (
        vol.Required(CONF_URL, default=default_url)
        if default_url is not None
        else vol.Required(CONF_URL)
    )
    token_field: Any = (
        vol.Required(CONF_TOKEN, default=default_token)
        if default_token is not None
        else vol.Required(CONF_TOKEN)
    )
    return vol.Schema(
        {
            url_field: TextSelector(TextSelectorConfig(type=TextSelectorType.URL)),
            token_field: TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
        }
    )


async def _async_validate_connection(
    hass,
    url: str,
    token: str,
) -> str | None:
    """Validate URL and token against the Bestelltool server.

    Returns an error key for the form or None when the connection works.
    """
    try:
        normalized_url = normalize_base_url(url)
    except ValueError:
        return "invalid_url"

    if not token.strip():
        return "invalid_auth"

    client = BestelltoolApiClient(
        base_url=normalized_url,
        token=token,
        session=async_get_clientsession(hass),
    )
    try:
        await client.async_get_status()
    except BestelltoolAuthError:
        return "invalid_auth"
    except (BestelltoolConnectionError, BestelltoolApiError):
        return "cannot_connect"
    except Exception:  # noqa: BLE001 - surfaced to the user as a generic error
        _LOGGER.exception("Unexpected error while validating the Bestelltool server")
        return "unknown"
    return None


class BestelltoolConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the Bestelltool config flow."""

    VERSION = 1

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Ask for the server URL and API token."""
        errors: dict[str, str] = {}

        if user_input is not None:
            error = await _async_validate_connection(
                self.hass,
                user_input[CONF_URL],
                user_input[CONF_TOKEN],
            )
            if error is not None:
                errors["base"] = error
            else:
                normalized_url = normalize_base_url(user_input[CONF_URL])
                await self.async_set_unique_id(normalized_url.lower())
                self._abort_if_unique_id_configured()

                return self.async_create_entry(
                    title=f"{NAME} ({urlsplit(normalized_url).hostname})",
                    data={
                        CONF_URL: normalized_url,
                        CONF_TOKEN: user_input[CONF_TOKEN],
                    },
                )

        return self.async_show_form(
            step_id="user",
            data_schema=_url_schema(),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> BestelltoolOptionsFlow:
        """Return the options flow."""
        return BestelltoolOptionsFlow()


class BestelltoolOptionsFlow(OptionsFlow):
    """Allow changing the server URL and API token later."""

    async def async_step_init(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Edit the connection settings."""
        current = {**self.config_entry.data, **self.config_entry.options}
        errors: dict[str, str] = {}

        if user_input is not None:
            error = await _async_validate_connection(
                self.hass,
                user_input[CONF_URL],
                user_input[CONF_TOKEN],
            )
            if error is not None:
                errors["base"] = error
            else:
                normalized_url = normalize_base_url(user_input[CONF_URL])
                return self.async_create_entry(
                    title="",
                    data={
                        CONF_URL: normalized_url,
                        CONF_TOKEN: user_input[CONF_TOKEN],
                    },
                )

        return self.async_show_form(
            step_id="init",
            data_schema=_url_schema(
                default_url=current.get(CONF_URL),
                default_token=current.get(CONF_TOKEN),
            ),
            errors=errors,
        )
