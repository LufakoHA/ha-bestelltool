"""Shared fixtures for the Bestelltool tests."""

from __future__ import annotations

from typing import Any

import pytest
import pytest_asyncio
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.bestelltool.const import CONF_TOKEN, CONF_URL, DOMAIN

TEST_URL = "http://bestelltool.local:3003"
TEST_TOKEN = "test-api-token"
STATUS_URL = f"{TEST_URL}/api/v1/ha/status"
WEBHOOK_URL = f"{TEST_URL}/api/v1/ha/webhook"


@pytest.fixture(scope="session", autouse=True)
def pycares_shutdown_thread():
    """Start pycares' shutdown thread before HA snapshots test threads."""
    import pycares

    channel = pycares.Channel()
    yield channel
    channel.close()


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable loading of custom integrations in all tests."""
    return


@pytest.fixture
def status_payload() -> dict[str, Any]:
    """Return a representative status response."""
    return {
        "open_orders": 3,
        "pending_approvals": 2,
        "open_amount_cents": 12345,
        "next_due_date": "2026-12-24",
        "current_print": {
            "position_id": 12,
            "order_id": 7,
            "order_number": "BT-1001",
            "title": "Vase",
            "customer_name": "Testkunde",
            "started_at": "2026-12-08T09:55:00Z",
        },
        "filament_warnings": [
            {
                "filament_id": 1,
                "name": "PLA Black",
                "display_name": "PLA Schwarz",
                "short": True,
                "demanded_grams": 450.0,
                "remaining_grams": 120.0,
            }
        ],
        "short_filaments": 1,
        "generated_at": "2026-12-08T10:00:00Z",
    }


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """Return a config entry for the test server."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Bestelltool (bestelltool.local)",
        data={CONF_URL: TEST_URL, CONF_TOKEN: TEST_TOKEN},
        unique_id=TEST_URL,
    )


@pytest_asyncio.fixture
async def setup_entry(
    hass: HomeAssistant,
    aioclient_mock,
    mock_config_entry: MockConfigEntry,
    status_payload: dict[str, Any],
) -> MockConfigEntry:
    """Set up the integration against a mocked Bestelltool server."""
    aioclient_mock.get(STATUS_URL, json=status_payload)
    aioclient_mock.put(WEBHOOK_URL, json={"ok": True})

    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    return mock_config_entry
