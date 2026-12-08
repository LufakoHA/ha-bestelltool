"""Coordinator and sensor tests for the Bestelltool integration."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant

from custom_components.bestelltool.const import DOMAIN

from .conftest import TEST_URL


def _entity_for_suffix(hass: HomeAssistant, entry_id: str, suffix: str):
    """Return the registry entry for an entity unique ID suffix."""
    from homeassistant.helpers import entity_registry as er

    registry = er.async_get(hass)
    unique_id = f"{entry_id}_{suffix}"
    for entity in registry.entities.values():
        if entity.unique_id == unique_id:
            return entity
    raise AssertionError(f"Entity with unique ID {unique_id} not found")


async def test_coordinator_and_sensors(
    hass: HomeAssistant,
    setup_entry,
    status_payload: dict[str, Any],
) -> None:
    """Setup fetches status, registers the webhook and exposes sensors."""
    runtime = hass.data[DOMAIN][setup_entry.entry_id]

    assert runtime.coordinator.data == status_payload
    assert runtime.coordinator.update_interval.total_seconds() == 60
    assert runtime.coordinator.client.base_url == TEST_URL
    assert runtime.webhook_secret
    assert runtime.webhook_id == f"{DOMAIN}_{setup_entry.entry_id}"

    open_orders = _entity_for_suffix(hass, setup_entry.entry_id, "open_orders")
    pending = _entity_for_suffix(hass, setup_entry.entry_id, "pending_approvals")
    amount = _entity_for_suffix(hass, setup_entry.entry_id, "open_amount")
    due_date = _entity_for_suffix(hass, setup_entry.entry_id, "next_due_date")
    current_print = _entity_for_suffix(hass, setup_entry.entry_id, "current_print")
    warnings = _entity_for_suffix(hass, setup_entry.entry_id, "filament_warnings")
    short = _entity_for_suffix(hass, setup_entry.entry_id, "short_filaments")
    button = _entity_for_suffix(hass, setup_entry.entry_id, "start_next_print")

    assert hass.states.get(open_orders.entity_id).state == "3"
    assert hass.states.get(pending.entity_id).state == "2"
    assert float(hass.states.get(amount.entity_id).state) == 123.45
    assert hass.states.get(due_date.entity_id).state == "2026-12-24"
    assert hass.states.get(warnings.entity_id).state == "1"
    assert hass.states.get(short.entity_id).state == "1"
    assert hass.states.get(button.entity_id) is not None

    print_state = hass.states.get(current_print.entity_id)
    assert print_state.state == "Vase"
    assert print_state.attributes["position_id"] == 12
    assert print_state.attributes["order_number"] == "BT-1001"
    assert print_state.attributes["customer_name"] == "Testkunde"

    warning_state = hass.states.get(warnings.entity_id)
    assert warning_state.attributes["warnings"] == status_payload["filament_warnings"]


async def test_coordinator_refresh_updates_sensors(
    hass: HomeAssistant,
    setup_entry,
    status_payload: dict[str, Any],
) -> None:
    """A coordinator refresh updates the sensor states."""
    runtime = hass.data[DOMAIN][setup_entry.entry_id]
    updated = {
        **status_payload,
        "open_orders": 9,
        "pending_approvals": 0,
        "open_amount_cents": 500,
    }

    with patch.object(
        runtime.client,
        "async_get_status",
        AsyncMock(return_value=updated),
    ):
        await runtime.coordinator.async_refresh()
        await hass.async_block_till_done()

    open_orders = _entity_for_suffix(hass, setup_entry.entry_id, "open_orders")
    pending = _entity_for_suffix(hass, setup_entry.entry_id, "pending_approvals")
    amount = _entity_for_suffix(hass, setup_entry.entry_id, "open_amount")

    assert hass.states.get(open_orders.entity_id).state == "9"
    assert hass.states.get(pending.entity_id).state == "0"
    assert float(hass.states.get(amount.entity_id).state) == 5.0
