"""Async API client for the Bestelltool server."""

from __future__ import annotations

import json as jsonlib
from typing import Any, Final, TypedDict
from urllib.parse import urlsplit, urlunsplit

import aiohttp

from .const import ORDER_TYPE_STANDARD_ALIAS

REQUEST_TIMEOUT: Final = aiohttp.ClientTimeout(total=15)


class BestelltoolError(Exception):
    """Base exception for Bestelltool errors."""


class BestelltoolConnectionError(BestelltoolError):
    """Raised when the Bestelltool server cannot be reached."""


class BestelltoolAuthError(BestelltoolError):
    """Raised when the API token is rejected."""


class BestelltoolApiError(BestelltoolError):
    """Raised when the Bestelltool server returns an error response."""

    def __init__(self, status: int, message: str) -> None:
        """Initialize the error."""
        super().__init__(f"HTTP {status}: {message}")
        self.status = status
        self.message = message


class CurrentPrint(TypedDict):
    """Currently running print."""

    position_id: int | None
    order_id: int | None
    order_number: str | None
    title: str | None
    customer_name: str | None
    started_at: str | None


class FilamentWarning(TypedDict):
    """A filament that may not have enough material left."""

    filament_id: int | None
    name: str
    display_name: str | None
    short: bool
    demanded_grams: float
    remaining_grams: float


class BestelltoolStatus(TypedDict):
    """Response of GET /api/v1/ha/status."""

    open_orders: int
    pending_approvals: int
    open_amount_cents: int
    next_due_date: str | None
    current_print: CurrentPrint | None
    filament_warnings: list[FilamentWarning]
    short_filaments: int
    generated_at: str


def normalize_base_url(value: str) -> str:
    """Validate and normalize a Bestelltool base URL.

    A scheme is required. Trailing slashes, query strings and fragments are removed.
    """
    url = value.strip()
    if not url:
        raise ValueError("URL must not be empty")

    parsed = urlsplit(url)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError("URL must start with http:// or https://")
    if not parsed.hostname:
        raise ValueError("URL must contain a host")
    if parsed.query or parsed.fragment:
        raise ValueError("URL must not contain a query or fragment")

    path = parsed.path.rstrip("/")
    for suffix in ("/api/v1", "/api"):
        if path.endswith(suffix):
            path = path[: -len(suffix)]
            break

    return urlunsplit((parsed.scheme.lower(), parsed.netloc, path, "", ""))


def normalize_order_type(value: str | None) -> str | None:
    """Translate the UI alias "standard" to the API value "commercial"."""
    if value == ORDER_TYPE_STANDARD_ALIAS:
        return "commercial"
    return value


class BestelltoolApiClient:
    """Small typed wrapper around the Bestelltool REST API."""

    def __init__(
        self,
        base_url: str,
        token: str,
        session: aiohttp.ClientSession,
    ) -> None:
        """Initialize the client."""
        self._base_url = normalize_base_url(base_url)
        self._token = token
        self._session = session

    @property
    def base_url(self) -> str:
        """Return the normalized base URL."""
        return self._base_url

    async def async_get_status(self) -> BestelltoolStatus:
        """Fetch the status summary."""
        return await self._async_request("GET", "/api/v1/ha/status")

    async def async_print_started(
        self,
        position_id: int | None = None,
        note: str | None = None,
    ) -> dict[str, Any]:
        """Report a started print."""
        return await self._async_request(
            "POST",
            "/api/v1/ha/print-started",
            json={"position_id": position_id, "note": note},
        )

    async def async_print_ended(
        self,
        position_id: int | None = None,
        success: bool = True,
        grams_actual: float | None = None,
        minutes_actual: int | None = None,
        note: str | None = None,
    ) -> dict[str, Any]:
        """Report an ended print."""
        return await self._async_request(
            "POST",
            "/api/v1/ha/print-ended",
            json={
                "position_id": position_id,
                "success": success,
                "grams_actual": grams_actual,
                "minutes_actual": minutes_actual,
                "note": note,
            },
        )

    async def async_set_webhook(
        self,
        url: str | None,
        secret: str | None,
        enabled: bool,
    ) -> dict[str, Any] | None:
        """Register, update or disable the Bestelltool webhook."""
        return await self._async_request(
            "PUT",
            "/api/v1/ha/webhook",
            json={"url": url, "secret": secret, "enabled": enabled},
        )

    async def async_approve_order(
        self,
        order_id: int,
        order_type: str,
        payment_mode: str,
    ) -> dict[str, Any]:
        """Approve an order."""
        return await self._async_request(
            "POST",
            f"/api/v1/orders/{order_id}/approve",
            json={
                "order_type": normalize_order_type(order_type),
                "payment_mode": payment_mode,
            },
        )

    async def async_reject_order(self, order_id: int, reason: str) -> dict[str, Any]:
        """Reject an order."""
        return await self._async_request(
            "POST",
            f"/api/v1/orders/{order_id}/reject",
            json={"reason": reason},
        )

    async def async_advance_order_status(
        self,
        order_id: int,
        order_type: str | None = None,
        payment_mode: str | None = None,
        note: str | None = None,
    ) -> dict[str, Any]:
        """Advance an order to its next status."""
        return await self._async_request(
            "POST",
            f"/api/v1/orders/{order_id}/advance",
            json={
                "order_type": normalize_order_type(order_type),
                "payment_mode": payment_mode,
                "note": note,
            },
        )

    async def async_advance_position_status(
        self,
        position_id: int,
        force: bool = False,
        note: str | None = None,
        grams_actual: float | None = None,
        minutes_actual: int | None = None,
    ) -> dict[str, Any]:
        """Advance a position to its next status."""
        return await self._async_request(
            "POST",
            f"/api/v1/positions/{position_id}/advance",
            json={
                "force": force,
                "note": note,
                "grams_actual": grams_actual,
                "minutes_actual": minutes_actual,
            },
        )

    async def async_cancel_order(
        self,
        order_id: int,
        reason: str | None = None,
    ) -> dict[str, Any]:
        """Cancel an order."""
        return await self._async_request(
            "POST",
            f"/api/v1/orders/{order_id}/cancel",
            json={"reason": reason},
        )

    async def async_get_order(self, order_id: int) -> dict[str, Any]:
        """Fetch a single order."""
        return await self._async_request("GET", f"/api/v1/orders/{order_id}")

    async def async_get_order_costs(self, order_id: int) -> dict[str, Any]:
        """Fetch the cost breakdown of an order."""
        return await self._async_request("GET", f"/api/v1/costs/orders/{order_id}")

    async def async_mark_paid(
        self,
        order_id: int,
        amount_cents: int | None = None,
        method: str = "manual",
    ) -> dict[str, Any]:
        """Record a payment, paying the remaining customer total by default."""
        if amount_cents is None:
            order = await self.async_get_order(order_id)
            costs = await self.async_get_order_costs(order_id)
            total_cents = int(costs.get("customer_total_cents") or 0)
            paid_cents = int(order.get("paid_total_cents") or 0)
            amount_cents = max(total_cents - paid_cents, 0)

        if amount_cents <= 0:
            raise BestelltoolApiError(400, "No outstanding amount to pay")

        return await self._async_request(
            "POST",
            f"/api/v1/orders/{order_id}/payments",
            json={"amount_cents": amount_cents, "method": method},
        )

    async def async_reorder_queue(self, position_ids: list[int]) -> dict[str, Any]:
        """Reorder the print queue."""
        return await self._async_request(
            "PUT",
            "/api/v1/queue",
            json={"position_ids": position_ids},
        )

    async def async_start_next_print(self) -> dict[str, Any]:
        """Start the next position in the queue."""
        return await self._async_request("POST", "/api/v1/queue/next")

    async def _async_request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
    ) -> Any:
        """Perform a request and translate transport and HTTP errors."""
        headers = {
            "Authorization": f"Bearer {self._token}",
            "Accept": "application/json",
        }

        try:
            async with self._session.request(
                method,
                f"{self._base_url}{path}",
                json=json,
                headers=headers,
                timeout=REQUEST_TIMEOUT,
            ) as response:
                body = await response.text()

                if response.status in {401, 403}:
                    raise BestelltoolAuthError("API token was rejected")
                if response.status >= 400:
                    raise BestelltoolApiError(
                        response.status,
                        _extract_error_message(body),
                    )
                if not body:
                    return None

                try:
                    return jsonlib.loads(body)
                except ValueError as err:
                    raise BestelltoolApiError(
                        response.status,
                        "Server returned invalid JSON",
                    ) from err
        except TimeoutError as err:
            raise BestelltoolConnectionError("Request to Bestelltool timed out") from err
        except aiohttp.ClientError as err:
            raise BestelltoolConnectionError(f"Could not connect to Bestelltool: {err}") from err


def _extract_error_message(body: str) -> str:
    """Extract a readable error message from an API response."""
    try:
        payload = jsonlib.loads(body)
    except ValueError:
        return body[:200] or "Unknown error"

    if isinstance(payload, dict):
        detail = payload.get("detail") or payload.get("message")
        if isinstance(detail, str):
            return detail
    return str(payload)[:200]
