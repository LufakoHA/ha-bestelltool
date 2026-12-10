"""Set up the Workprint integration."""

from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
from dataclasses import dataclass

from aiohttp import web
from homeassistant.components import webhook
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import WorkprintApiClient, WorkprintError
from .const import (
    CONF_TOKEN,
    CONF_URL,
    DOMAIN,
    NAME,
    PLATFORMS,
    WEBHOOK_EVENT_HEADERS,
    WEBHOOK_SIGNATURE_HEADERS,
)
from .coordinator import WorkprintCoordinator
from .services import async_setup_services

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


@dataclass(slots=True)
class WorkprintRuntimeData:
    """Runtime objects belonging to one config entry."""

    client: WorkprintApiClient
    coordinator: WorkprintCoordinator
    webhook_id: str
    webhook_secret: str


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up the Workprint integration and its actions."""
    hass.data.setdefault(DOMAIN, {})
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Workprint from a config entry."""
    data = {**entry.data, **entry.options}
    client = WorkprintApiClient(
        base_url=data[CONF_URL],
        token=data[CONF_TOKEN],
        session=async_get_clientsession(hass),
    )
    coordinator = WorkprintCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()

    webhook_id = f"{DOMAIN}_{entry.entry_id}"
    webhook_secret = secrets.token_hex(32)
    webhook.async_register(
        hass,
        DOMAIN,
        NAME,
        webhook_id,
        _async_create_webhook_handler(coordinator, webhook_secret),
    )

    try:
        webhook_url = webhook.async_generate_url(hass, webhook_id)
        await client.async_set_webhook(webhook_url, webhook_secret, True)
    except WorkprintError as err:
        _LOGGER.warning(
            "Could not register the Workprint webhook; polling remains active: %s",
            err,
        )

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = WorkprintRuntimeData(
        client=client,
        coordinator=coordinator,
        webhook_id=webhook_id,
        webhook_secret=webhook_secret,
    )

    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))

    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except Exception:
        webhook.async_unregister(hass, webhook_id)
        hass.data[DOMAIN].pop(entry.entry_id, None)
        await coordinator.async_shutdown()
        raise

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a Workprint config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if not unload_ok:
        return False

    runtime: WorkprintRuntimeData | None = hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    if runtime is not None:
        webhook.async_unregister(hass, runtime.webhook_id)
        try:
            await runtime.client.async_set_webhook(None, None, False)
        except WorkprintError as err:
            _LOGGER.warning("Could not disable the Workprint webhook: %s", err)
        await runtime.coordinator.async_shutdown()

    return True


async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the entry after options changed."""
    await hass.config_entries.async_reload(entry.entry_id)


def _first_header(headers, names: tuple[str, ...]) -> str:
    """Return the first header value that is present."""

    for name in names:
        value = headers.get(name)
        if value:
            return value
    return ""


def _async_create_webhook_handler(
    coordinator: WorkprintCoordinator,
    secret: str,
):
    """Create a signed webhook handler for one config entry."""

    async def _async_handle_webhook(
        hass: HomeAssistant,
        webhook_id: str,
        request: web.Request,
    ) -> web.Response:
        """Verify the signature and request a coordinator refresh."""
        body = await request.read()
        signature = _first_header(request.headers, WEBHOOK_SIGNATURE_HEADERS)
        expected = "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()

        if not signature or not hmac.compare_digest(signature, expected):
            _LOGGER.warning("Rejected Workprint webhook with an invalid signature")
            return web.Response(status=401)

        _LOGGER.debug(
            "Workprint webhook received: %s",
            _first_header(request.headers, WEBHOOK_EVENT_HEADERS) or "unknown",
        )
        hass.async_create_task(
            coordinator.async_request_refresh(),
            f"{DOMAIN} webhook refresh",
        )
        return web.Response(status=200)

    return _async_handle_webhook
