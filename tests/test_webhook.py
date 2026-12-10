"""Webhook tests for the Workprint integration."""

from __future__ import annotations

import hashlib
import hmac
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant

from custom_components.bestelltool.const import DOMAIN


def _signature(secret: str, body: bytes) -> str:
    """Build the Workprint webhook signature."""
    digest = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


async def test_webhook_rejects_bad_signature(
    hass: HomeAssistant,
    hass_client,
    setup_entry,
) -> None:
    """A webhook without a valid HMAC signature is rejected."""
    runtime = hass.data[DOMAIN][setup_entry.entry_id]
    client = await hass_client()
    body = b'{"event":"status_changed"}'

    with patch.object(
        runtime.coordinator,
        "async_request_refresh",
        AsyncMock(),
    ) as refresh:
        response = await client.post(
            f"/api/webhook/{runtime.webhook_id}",
            data=body,
            headers={
                "X-Workprint-Event": "status_changed",
                "X-Workprint-Signature": "sha256=deadbeef",
            },
        )

    assert response.status == 401
    refresh.assert_not_awaited()


async def test_webhook_accepts_valid_signature(
    hass: HomeAssistant,
    hass_client,
    setup_entry,
) -> None:
    """A correctly signed webhook requests a coordinator refresh."""
    runtime = hass.data[DOMAIN][setup_entry.entry_id]
    client = await hass_client()
    body = b'{"event":"status_changed"}'

    with patch.object(
        runtime.coordinator,
        "async_request_refresh",
        AsyncMock(),
    ) as refresh:
        response = await client.post(
            f"/api/webhook/{runtime.webhook_id}",
            data=body,
            headers={
                "X-Workprint-Event": "status_changed",
                "X-Workprint-Signature": _signature(runtime.webhook_secret, body),
            },
        )
        await hass.async_block_till_done()

    assert response.status == 200
    refresh.assert_awaited_once()


async def test_webhook_accepts_the_legacy_header_names(
    hass: HomeAssistant,
    hass_client,
    setup_entry,
) -> None:
    """Servers before the rename sent the old header names; both are valid."""
    runtime = hass.data[DOMAIN][setup_entry.entry_id]
    client = await hass_client()
    body = b'{"event":"status_changed"}'

    with patch.object(
        runtime.coordinator,
        "async_request_refresh",
        AsyncMock(),
    ) as refresh:
        response = await client.post(
            f"/api/webhook/{runtime.webhook_id}",
            data=body,
            headers={
                "X-Bestelltool-Event": "status_changed",
                "X-Bestelltool-Signature": _signature(runtime.webhook_secret, body),
            },
        )
        await hass.async_block_till_done()

    assert response.status == 200
    refresh.assert_awaited_once()


async def test_unload_disables_webhook(
    hass: HomeAssistant,
    setup_entry,
) -> None:
    """Unloading the entry disables and unregisters the webhook."""
    runtime = hass.data[DOMAIN][setup_entry.entry_id]

    with patch.object(
        runtime.client,
        "async_set_webhook",
        AsyncMock(),
    ) as set_webhook:
        assert await hass.config_entries.async_unload(setup_entry.entry_id)
        await hass.async_block_till_done()

    set_webhook.assert_awaited_once_with(None, None, False)
    assert setup_entry.entry_id not in hass.data[DOMAIN]
