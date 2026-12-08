"""Config flow tests for the Bestelltool integration."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.bestelltool.const import CONF_TOKEN, CONF_URL, DOMAIN

from .conftest import STATUS_URL, TEST_TOKEN, TEST_URL, WEBHOOK_URL


async def test_user_flow_success(
    hass: HomeAssistant,
    aioclient_mock,
    status_payload: dict[str, Any],
) -> None:
    """A valid URL and token create a config entry."""
    aioclient_mock.get(STATUS_URL, json=status_payload)
    aioclient_mock.put(WEBHOOK_URL, json={"enabled": True, "url": "test", "secret_set": True})

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] is FlowResultType.FORM

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_URL: f"{TEST_URL}/", CONF_TOKEN: TEST_TOKEN},
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_URL: TEST_URL, CONF_TOKEN: TEST_TOKEN}
    assert result["title"] == "Bestelltool (bestelltool.local)"

    calls = [call for call in aioclient_mock.mock_calls if str(call[1]) == STATUS_URL]
    assert len(calls) >= 1
    assert calls[0][3]["Authorization"] == f"Bearer {TEST_TOKEN}"


async def test_user_flow_invalid_auth(
    hass: HomeAssistant,
    aioclient_mock,
) -> None:
    """A rejected token shows the invalid_auth error."""
    aioclient_mock.get(STATUS_URL, status=401, text="unauthorized")

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_URL: TEST_URL, CONF_TOKEN: "wrong-token"},
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_user_flow_cannot_connect(
    hass: HomeAssistant,
    aioclient_mock,
) -> None:
    """A server that is down shows the cannot_connect error."""
    aioclient_mock.get(STATUS_URL, status=503, text="unavailable")

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_URL: TEST_URL, CONF_TOKEN: TEST_TOKEN},
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_user_flow_invalid_url(hass: HomeAssistant) -> None:
    """A URL without http(s) is rejected before any request."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_URL: "bestelltool.local:3003", CONF_TOKEN: TEST_TOKEN},
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_url"}
