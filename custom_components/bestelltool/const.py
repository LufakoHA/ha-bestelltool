"""Constants for the Workprint integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

from homeassistant.const import Platform

DOMAIN: Final = "bestelltool"
NAME: Final = "Workprint"

CONF_URL: Final = "url"
CONF_TOKEN: Final = "token"

DEFAULT_SCAN_INTERVAL: Final = timedelta(seconds=60)

PLATFORMS: Final = [Platform.SENSOR, Platform.BUTTON]

# Attributes used by actions.
ATTR_ORDER_ID: Final = "order_id"
ATTR_ORDER_TYPE: Final = "order_type"
ATTR_PAYMENT_MODE: Final = "payment_mode"
ATTR_REASON: Final = "reason"
ATTR_POSITION_ID: Final = "position_id"
ATTR_FORCE: Final = "force"
ATTR_NOTE: Final = "note"
ATTR_AMOUNT_CENTS: Final = "amount_cents"
ATTR_METHOD: Final = "method"
ATTR_POSITION_IDS: Final = "position_ids"
ATTR_SUCCESS: Final = "success"
ATTR_GRAMS_ACTUAL: Final = "grams_actual"
ATTR_MINUTES_ACTUAL: Final = "minutes_actual"

# Actions.
SERVICE_APPROVE_ORDER: Final = "approve_order"
SERVICE_REJECT_ORDER: Final = "reject_order"
SERVICE_ADVANCE_ORDER_STATUS: Final = "advance_order_status"
SERVICE_ADVANCE_POSITION_STATUS: Final = "advance_position_status"
SERVICE_CANCEL_ORDER: Final = "cancel_order"
SERVICE_MARK_PAID: Final = "mark_paid"
SERVICE_REORDER_QUEUE: Final = "reorder_queue"
SERVICE_PRINT_STARTED: Final = "print_started"
SERVICE_PRINT_ENDED: Final = "print_ended"

ORDER_TYPES: Final = ["friends_family", "commercial"]
ORDER_TYPE_STANDARD_ALIAS: Final = "standard"
PAYMENT_MODES: Final = ["after_print", "prepay"]

# Webhook. The server sends both names since v1.7.1; the second one is the
# spelling used before the product was renamed.
WEBHOOK_SIGNATURE_HEADERS: Final = (
    "X-Workprint-Signature",
    "X-Bestelltool-Signature",
)
WEBHOOK_EVENT_HEADERS: Final = (
    "X-Workprint-Event",
    "X-Bestelltool-Event",
)
