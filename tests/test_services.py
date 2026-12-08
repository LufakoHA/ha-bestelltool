"""Service and button tests for the Bestelltool integration."""

from __future__ import annotations

from homeassistant.core import HomeAssistant

from custom_components.bestelltool.const import (
    DOMAIN,
    SERVICE_ADVANCE_ORDER_STATUS,
    SERVICE_ADVANCE_POSITION_STATUS,
    SERVICE_APPROVE_ORDER,
    SERVICE_CANCEL_ORDER,
    SERVICE_MARK_PAID,
    SERVICE_PRINT_ENDED,
    SERVICE_PRINT_STARTED,
    SERVICE_REJECT_ORDER,
    SERVICE_REORDER_QUEUE,
)

from .conftest import TEST_URL


def _calls(aioclient_mock, method: str, path: str):
    """Return matching recorded HTTP calls."""
    url = f"{TEST_URL}{path}"
    return [
        call
        for call in aioclient_mock.mock_calls
        if call[0].lower() == method.lower() and str(call[1]) == url
    ]


async def test_advance_order_status_uses_advance_endpoint(
    hass: HomeAssistant,
    aioclient_mock,
    setup_entry,
) -> None:
    """The advance action posts no arbitrary status and translates standard."""
    aioclient_mock.post(
        f"{TEST_URL}/api/v1/orders/42/advance",
        json={"handled": True},
    )

    await hass.services.async_call(
        DOMAIN,
        SERVICE_ADVANCE_ORDER_STATUS,
        {
            "order_id": 42,
            "order_type": "standard",
            "payment_mode": "after_print",
            "note": "Kunde informiert",
        },
        blocking=True,
    )
    await hass.async_block_till_done()

    calls = _calls(aioclient_mock, "post", "/api/v1/orders/42/advance")
    assert len(calls) == 1
    assert calls[0][2] == {
        "order_type": "commercial",
        "payment_mode": "after_print",
        "note": "Kunde informiert",
    }


async def test_advance_position_status_payload(
    hass: HomeAssistant,
    aioclient_mock,
    setup_entry,
) -> None:
    """The position advance action uses only the advance payload fields."""
    aioclient_mock.post(
        f"{TEST_URL}/api/v1/positions/12/advance",
        json={"handled": True},
    )

    await hass.services.async_call(
        DOMAIN,
        SERVICE_ADVANCE_POSITION_STATUS,
        {
            "position_id": 12,
            "force": True,
            "note": "Neu gestartet",
            "grams_actual": 82.5,
            "minutes_actual": 95,
        },
        blocking=True,
    )
    await hass.async_block_till_done()

    calls = _calls(aioclient_mock, "post", "/api/v1/positions/12/advance")
    assert len(calls) == 1
    assert calls[0][2] == {
        "force": True,
        "note": "Neu gestartet",
        "grams_actual": 82.5,
        "minutes_actual": 95,
    }
    assert "status" not in calls[0][2]


async def test_cancel_order_payload(
    hass: HomeAssistant,
    aioclient_mock,
    setup_entry,
) -> None:
    """The cancel action sends only the reason."""
    aioclient_mock.post(
        f"{TEST_URL}/api/v1/orders/7/cancel",
        json={"handled": True},
    )

    await hass.services.async_call(
        DOMAIN,
        SERVICE_CANCEL_ORDER,
        {"order_id": 7, "reason": "Kunde hat abgesagt"},
        blocking=True,
    )
    await hass.async_block_till_done()

    calls = _calls(aioclient_mock, "post", "/api/v1/orders/7/cancel")
    assert len(calls) == 1
    assert calls[0][2] == {"reason": "Kunde hat abgesagt"}


async def test_approve_and_reject_payloads(
    hass: HomeAssistant,
    aioclient_mock,
    setup_entry,
) -> None:
    """Approve and reject remain available with their expected payloads."""
    aioclient_mock.post(
        f"{TEST_URL}/api/v1/orders/3/approve",
        json={"handled": True},
    )
    aioclient_mock.post(
        f"{TEST_URL}/api/v1/orders/4/reject",
        json={"handled": True},
    )

    await hass.services.async_call(
        DOMAIN,
        SERVICE_APPROVE_ORDER,
        {
            "order_id": 3,
            "order_type": "standard",
            "payment_mode": "prepay",
        },
        blocking=True,
    )
    await hass.services.async_call(
        DOMAIN,
        SERVICE_REJECT_ORDER,
        {"order_id": 4, "reason": "Zu groß"},
        blocking=True,
    )
    await hass.async_block_till_done()

    approve_calls = _calls(aioclient_mock, "post", "/api/v1/orders/3/approve")
    reject_calls = _calls(aioclient_mock, "post", "/api/v1/orders/4/reject")
    assert approve_calls[0][2] == {
        "order_type": "commercial",
        "payment_mode": "prepay",
    }
    assert reject_calls[0][2] == {"reason": "Zu groß"}


async def test_mark_paid_explicit_amount(
    hass: HomeAssistant,
    aioclient_mock,
    setup_entry,
) -> None:
    """Marking paid with an amount posts that amount."""
    aioclient_mock.post(
        f"{TEST_URL}/api/v1/orders/5/payments",
        json={"id": 1},
    )

    await hass.services.async_call(
        DOMAIN,
        SERVICE_MARK_PAID,
        {"order_id": 5, "amount_cents": 1000, "method": "bar"},
        blocking=True,
    )
    await hass.async_block_till_done()

    calls = _calls(aioclient_mock, "post", "/api/v1/orders/5/payments")
    assert calls[0][2] == {"amount_cents": 1000, "method": "bar"}


async def test_mark_paid_pays_remaining_total(
    hass: HomeAssistant,
    aioclient_mock,
    setup_entry,
) -> None:
    """Without an amount the remaining customer total is paid."""
    aioclient_mock.get(
        f"{TEST_URL}/api/v1/orders/5",
        json={"id": 5, "paid_total_cents": 500},
    )
    aioclient_mock.get(
        f"{TEST_URL}/api/v1/costs/orders/5",
        json={"order_id": 5, "customer_total_cents": 2000},
    )
    aioclient_mock.post(
        f"{TEST_URL}/api/v1/orders/5/payments",
        json={"id": 1},
    )

    await hass.services.async_call(
        DOMAIN,
        SERVICE_MARK_PAID,
        {"order_id": 5},
        blocking=True,
    )
    await hass.async_block_till_done()

    calls = _calls(aioclient_mock, "post", "/api/v1/orders/5/payments")
    assert calls[0][2] == {"amount_cents": 1500, "method": "manual"}


async def test_reorder_queue_and_print_events(
    hass: HomeAssistant,
    aioclient_mock,
    setup_entry,
) -> None:
    """Queue reordering and print event actions use the documented payloads."""
    aioclient_mock.put(
        f"{TEST_URL}/api/v1/queue",
        json={"queue": []},
    )
    aioclient_mock.post(
        f"{TEST_URL}/api/v1/ha/print-started",
        json={"handled": True},
    )
    aioclient_mock.post(
        f"{TEST_URL}/api/v1/ha/print-ended",
        json={"handled": True},
    )

    await hass.services.async_call(
        DOMAIN,
        SERVICE_REORDER_QUEUE,
        {"position_ids": [12, 8, 15]},
        blocking=True,
    )
    await hass.services.async_call(
        DOMAIN,
        SERVICE_PRINT_STARTED,
        {"position_id": 12, "note": "Bambu gestartet"},
        blocking=True,
    )
    await hass.services.async_call(
        DOMAIN,
        SERVICE_PRINT_ENDED,
        {
            "position_id": 12,
            "success": False,
            "grams_actual": 41.5,
            "minutes_actual": 67,
            "note": "Fehler",
        },
        blocking=True,
    )
    await hass.async_block_till_done()

    queue_calls = _calls(aioclient_mock, "put", "/api/v1/queue")
    started_calls = _calls(aioclient_mock, "post", "/api/v1/ha/print-started")
    ended_calls = _calls(aioclient_mock, "post", "/api/v1/ha/print-ended")

    assert queue_calls[0][2] == {"position_ids": [12, 8, 15]}
    assert started_calls[0][2] == {
        "position_id": 12,
        "note": "Bambu gestartet",
    }
    assert ended_calls[0][2] == {
        "position_id": 12,
        "success": False,
        "grams_actual": 41.5,
        "minutes_actual": 67,
        "note": "Fehler",
    }


async def test_start_next_print_button(
    hass: HomeAssistant,
    aioclient_mock,
    setup_entry,
) -> None:
    """Pressing the button calls the queue next endpoint."""
    from homeassistant.helpers import entity_registry as er

    aioclient_mock.post(
        f"{TEST_URL}/api/v1/queue/next",
        json={"id": 12},
    )
    registry = er.async_get(hass)
    entity_id = next(
        entity.entity_id
        for entity in registry.entities.values()
        if entity.unique_id == f"{setup_entry.entry_id}_start_next_print"
    )

    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": entity_id},
        blocking=True,
    )
    await hass.async_block_till_done()

    calls = _calls(aioclient_mock, "post", "/api/v1/queue/next")
    assert len(calls) == 1
    assert calls[0][2] is None


async def test_no_arbitrary_status_action(
    hass: HomeAssistant,
    setup_entry,
) -> None:
    """The legacy arbitrary set_position_status action does not exist."""
    runtime = hass.data[DOMAIN][setup_entry.entry_id]

    assert not hass.services.has_service(DOMAIN, "set_position_status")
    assert not hasattr(runtime.client, "async_set_position_status")
