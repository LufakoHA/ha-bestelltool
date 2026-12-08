"""Actions for the Bestelltool integration."""

from __future__ import annotations

from collections.abc import Awaitable
from functools import partial
from typing import Any

import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv

from .api import BestelltoolAuthError, BestelltoolError
from .const import (
    ATTR_AMOUNT_CENTS,
    ATTR_FORCE,
    ATTR_GRAMS_ACTUAL,
    ATTR_METHOD,
    ATTR_MINUTES_ACTUAL,
    ATTR_NOTE,
    ATTR_ORDER_ID,
    ATTR_ORDER_TYPE,
    ATTR_PAYMENT_MODE,
    ATTR_POSITION_ID,
    ATTR_POSITION_IDS,
    ATTR_REASON,
    ATTR_SUCCESS,
    DOMAIN,
    ORDER_TYPE_STANDARD_ALIAS,
    ORDER_TYPES,
    PAYMENT_MODES,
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
from .coordinator import BestelltoolCoordinator

ORDER_TYPE_OPTIONS = [*ORDER_TYPES, ORDER_TYPE_STANDARD_ALIAS]

APPROVE_ORDER_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_ORDER_ID): cv.positive_int,
        vol.Required(ATTR_ORDER_TYPE): vol.In(ORDER_TYPE_OPTIONS),
        vol.Required(ATTR_PAYMENT_MODE): vol.In(PAYMENT_MODES),
    }
)

REJECT_ORDER_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_ORDER_ID): cv.positive_int,
        vol.Required(ATTR_REASON): vol.All(cv.string, vol.Length(min=1)),
    }
)

ADVANCE_ORDER_STATUS_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_ORDER_ID): cv.positive_int,
        vol.Optional(ATTR_ORDER_TYPE): vol.Any(None, vol.In(ORDER_TYPE_OPTIONS)),
        vol.Optional(ATTR_PAYMENT_MODE): vol.Any(None, vol.In(PAYMENT_MODES)),
        vol.Optional(ATTR_NOTE): vol.Any(None, cv.string),
    }
)

ADVANCE_POSITION_STATUS_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_POSITION_ID): cv.positive_int,
        vol.Optional(ATTR_FORCE, default=False): cv.boolean,
        vol.Optional(ATTR_NOTE): vol.Any(None, cv.string),
        vol.Optional(ATTR_GRAMS_ACTUAL): vol.Any(
            None, vol.All(vol.Coerce(float), vol.Range(min=0))
        ),
        vol.Optional(ATTR_MINUTES_ACTUAL): vol.Any(
            None, vol.All(vol.Coerce(int), vol.Range(min=0))
        ),
    }
)

CANCEL_ORDER_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_ORDER_ID): cv.positive_int,
        vol.Optional(ATTR_REASON): vol.Any(None, cv.string),
    }
)

MARK_PAID_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_ORDER_ID): cv.positive_int,
        vol.Optional(ATTR_AMOUNT_CENTS): vol.All(vol.Coerce(int), vol.Range(min=1)),
        vol.Optional(ATTR_METHOD, default="manual"): vol.All(cv.string, vol.Length(min=1)),
    }
)

REORDER_QUEUE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_POSITION_IDS): vol.All(
            cv.ensure_list,
            [cv.positive_int],
            vol.Length(min=1),
        )
    }
)

PRINT_STARTED_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_POSITION_ID): vol.Any(None, cv.positive_int),
        vol.Optional(ATTR_NOTE): vol.Any(None, cv.string),
    }
)

PRINT_ENDED_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_POSITION_ID): vol.Any(None, cv.positive_int),
        vol.Optional(ATTR_SUCCESS, default=True): cv.boolean,
        vol.Optional(ATTR_GRAMS_ACTUAL): vol.Any(
            None, vol.All(vol.Coerce(float), vol.Range(min=0))
        ),
        vol.Optional(ATTR_MINUTES_ACTUAL): vol.Any(
            None, vol.All(vol.Coerce(int), vol.Range(min=0))
        ),
        vol.Optional(ATTR_NOTE): vol.Any(None, cv.string),
    }
)


def async_setup_services(hass: HomeAssistant) -> None:
    """Register the Bestelltool actions once per Home Assistant instance."""
    services = (
        (
            SERVICE_APPROVE_ORDER,
            _async_handle_approve_order,
            APPROVE_ORDER_SCHEMA,
        ),
        (
            SERVICE_REJECT_ORDER,
            _async_handle_reject_order,
            REJECT_ORDER_SCHEMA,
        ),
        (
            SERVICE_ADVANCE_ORDER_STATUS,
            _async_handle_advance_order_status,
            ADVANCE_ORDER_STATUS_SCHEMA,
        ),
        (
            SERVICE_ADVANCE_POSITION_STATUS,
            _async_handle_advance_position_status,
            ADVANCE_POSITION_STATUS_SCHEMA,
        ),
        (
            SERVICE_CANCEL_ORDER,
            _async_handle_cancel_order,
            CANCEL_ORDER_SCHEMA,
        ),
        (
            SERVICE_MARK_PAID,
            _async_handle_mark_paid,
            MARK_PAID_SCHEMA,
        ),
        (
            SERVICE_REORDER_QUEUE,
            _async_handle_reorder_queue,
            REORDER_QUEUE_SCHEMA,
        ),
        (
            SERVICE_PRINT_STARTED,
            _async_handle_print_started,
            PRINT_STARTED_SCHEMA,
        ),
        (
            SERVICE_PRINT_ENDED,
            _async_handle_print_ended,
            PRINT_ENDED_SCHEMA,
        ),
    )

    for service, handler, schema in services:
        if not hass.services.has_service(DOMAIN, service):
            hass.services.async_register(
                DOMAIN,
                service,
                partial(handler, hass),
                schema=schema,
            )


def _async_get_coordinator(hass: HomeAssistant) -> BestelltoolCoordinator:
    """Return the coordinator of the first configured Bestelltool instance."""
    entries = hass.data.get(DOMAIN)
    if not entries:
        raise HomeAssistantError("Bestelltool is not configured")
    return next(iter(entries.values())).coordinator


async def _async_call(awaitable: Awaitable[Any]) -> None:
    """Await an API call and translate errors for Home Assistant."""
    try:
        await awaitable
    except BestelltoolAuthError as err:
        raise HomeAssistantError("Bestelltool rejected the API token") from err
    except BestelltoolError as err:
        raise HomeAssistantError(f"Bestelltool request failed: {err}") from err


async def _async_handle_approve_order(hass: HomeAssistant, call: ServiceCall) -> None:
    """Approve an order."""
    coordinator = _async_get_coordinator(hass)
    await _async_call(
        coordinator.client.async_approve_order(
            order_id=call.data[ATTR_ORDER_ID],
            order_type=call.data[ATTR_ORDER_TYPE],
            payment_mode=call.data[ATTR_PAYMENT_MODE],
        )
    )
    await coordinator.async_request_refresh()


async def _async_handle_reject_order(hass: HomeAssistant, call: ServiceCall) -> None:
    """Reject an order."""
    coordinator = _async_get_coordinator(hass)
    await _async_call(
        coordinator.client.async_reject_order(
            order_id=call.data[ATTR_ORDER_ID],
            reason=call.data[ATTR_REASON],
        )
    )
    await coordinator.async_request_refresh()


async def _async_handle_advance_order_status(
    hass: HomeAssistant,
    call: ServiceCall,
) -> None:
    """Advance an order to its next status."""
    coordinator = _async_get_coordinator(hass)
    await _async_call(
        coordinator.client.async_advance_order_status(
            order_id=call.data[ATTR_ORDER_ID],
            order_type=call.data.get(ATTR_ORDER_TYPE),
            payment_mode=call.data.get(ATTR_PAYMENT_MODE),
            note=call.data.get(ATTR_NOTE),
        )
    )
    await coordinator.async_request_refresh()


async def _async_handle_advance_position_status(
    hass: HomeAssistant,
    call: ServiceCall,
) -> None:
    """Advance a position to its next status."""
    coordinator = _async_get_coordinator(hass)
    await _async_call(
        coordinator.client.async_advance_position_status(
            position_id=call.data[ATTR_POSITION_ID],
            force=call.data[ATTR_FORCE],
            note=call.data.get(ATTR_NOTE),
            grams_actual=call.data.get(ATTR_GRAMS_ACTUAL),
            minutes_actual=call.data.get(ATTR_MINUTES_ACTUAL),
        )
    )
    await coordinator.async_request_refresh()


async def _async_handle_cancel_order(hass: HomeAssistant, call: ServiceCall) -> None:
    """Cancel an order."""
    coordinator = _async_get_coordinator(hass)
    await _async_call(
        coordinator.client.async_cancel_order(
            order_id=call.data[ATTR_ORDER_ID],
            reason=call.data.get(ATTR_REASON),
        )
    )
    await coordinator.async_request_refresh()


async def _async_handle_mark_paid(hass: HomeAssistant, call: ServiceCall) -> None:
    """Mark an order as paid, optionally with an explicit amount."""
    coordinator = _async_get_coordinator(hass)
    await _async_call(
        coordinator.client.async_mark_paid(
            order_id=call.data[ATTR_ORDER_ID],
            amount_cents=call.data.get(ATTR_AMOUNT_CENTS),
            method=call.data[ATTR_METHOD],
        )
    )
    await coordinator.async_request_refresh()


async def _async_handle_reorder_queue(hass: HomeAssistant, call: ServiceCall) -> None:
    """Reorder the print queue."""
    coordinator = _async_get_coordinator(hass)
    await _async_call(
        coordinator.client.async_reorder_queue(
            position_ids=call.data[ATTR_POSITION_IDS],
        )
    )
    await coordinator.async_request_refresh()


async def _async_handle_print_started(hass: HomeAssistant, call: ServiceCall) -> None:
    """Report a started print."""
    coordinator = _async_get_coordinator(hass)
    await _async_call(
        coordinator.client.async_print_started(
            position_id=call.data.get(ATTR_POSITION_ID),
            note=call.data.get(ATTR_NOTE),
        )
    )
    await coordinator.async_request_refresh()


async def _async_handle_print_ended(hass: HomeAssistant, call: ServiceCall) -> None:
    """Report an ended print."""
    coordinator = _async_get_coordinator(hass)
    await _async_call(
        coordinator.client.async_print_ended(
            position_id=call.data.get(ATTR_POSITION_ID),
            success=call.data[ATTR_SUCCESS],
            grams_actual=call.data.get(ATTR_GRAMS_ACTUAL),
            minutes_actual=call.data.get(ATTR_MINUTES_ACTUAL),
            note=call.data.get(ATTR_NOTE),
        )
    )
    await coordinator.async_request_refresh()
