"""Sensor platform for the Bestelltool integration."""

from __future__ import annotations

from datetime import date
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import BestelltoolCoordinator
from .entity import BestelltoolEntity

COUNT_SENSORS: tuple[SensorEntityDescription, ...] = (
    SensorEntityDescription(
        key="open_orders",
        translation_key="open_orders",
        icon="mdi:clipboard-list-outline",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorEntityDescription(
        key="pending_approvals",
        translation_key="pending_approvals",
        icon="mdi:clipboard-check-outline",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorEntityDescription(
        key="short_filaments",
        translation_key="short_filaments",
        icon="mdi:printer-3d-nozzle-alert",
        state_class=SensorStateClass.MEASUREMENT,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Bestelltool sensors from a config entry."""
    coordinator: BestelltoolCoordinator = hass.data[DOMAIN][entry.entry_id].coordinator

    async_add_entities(
        [
            *(
                BestelltoolCountSensor(coordinator, entry, description)
                for description in COUNT_SENSORS
            ),
            BestelltoolOpenAmountSensor(coordinator, entry),
            BestelltoolNextDueDateSensor(coordinator, entry),
            BestelltoolCurrentPrintSensor(coordinator, entry),
            BestelltoolFilamentWarningsSensor(coordinator, entry),
        ]
    )


class BestelltoolCountSensor(BestelltoolEntity, SensorEntity):
    """Sensor showing an integer counter from the status response."""

    def __init__(
        self,
        coordinator: BestelltoolCoordinator,
        entry: ConfigEntry,
        description: SensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry, description.key)
        self.entity_description = description
        self._attr_translation_key = description.translation_key

    @property
    def native_value(self) -> int:
        """Return the counter value."""
        value = self.coordinator.data.get(self.entity_description.key)
        return int(value) if value is not None else 0


class BestelltoolOpenAmountSensor(BestelltoolEntity, SensorEntity):
    """Sensor showing the open amount in euro."""

    _attr_translation_key = "open_amount"
    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_native_unit_of_measurement = "EUR"
    _attr_icon = "mdi:cash-multiple"

    def __init__(
        self,
        coordinator: BestelltoolCoordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry, "open_amount")

    @property
    def native_value(self) -> float:
        """Return the open amount as euro."""
        cents = self.coordinator.data.get("open_amount_cents") or 0
        return round(int(cents) / 100, 2)


class BestelltoolNextDueDateSensor(BestelltoolEntity, SensorEntity):
    """Sensor showing the next requested due date."""

    _attr_translation_key = "next_due_date"
    _attr_device_class = SensorDeviceClass.DATE
    _attr_icon = "mdi:calendar-clock"

    def __init__(
        self,
        coordinator: BestelltoolCoordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry, "next_due_date")

    @property
    def native_value(self) -> date | None:
        """Return the next due date."""
        value = self.coordinator.data.get("next_due_date")
        if not value:
            return None
        try:
            return date.fromisoformat(value)
        except (TypeError, ValueError):
            return None


class BestelltoolCurrentPrintSensor(BestelltoolEntity, SensorEntity):
    """Sensor showing the currently running print."""

    _attr_translation_key = "current_print"
    _attr_icon = "mdi:printer-3d"

    def __init__(
        self,
        coordinator: BestelltoolCoordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry, "current_print")

    @property
    def native_value(self) -> str | None:
        """Return the title of the current print."""
        current_print = self.coordinator.data.get("current_print")
        if not current_print:
            return None
        return current_print.get("title")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return details about the current print."""
        current_print = self.coordinator.data.get("current_print") or {}
        return {
            "position_id": current_print.get("position_id"),
            "order_id": current_print.get("order_id"),
            "order_number": current_print.get("order_number"),
            "title": current_print.get("title"),
            "customer_name": current_print.get("customer_name"),
            "started_at": current_print.get("started_at"),
        }


class BestelltoolFilamentWarningsSensor(BestelltoolEntity, SensorEntity):
    """Sensor showing the number of filament warnings."""

    _attr_translation_key = "filament_warnings"
    _attr_icon = "mdi:alert-circle-outline"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: BestelltoolCoordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry, "filament_warnings")

    @property
    def native_value(self) -> int:
        """Return the number of warnings."""
        return len(self.coordinator.data.get("filament_warnings") or [])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the warning list."""
        return {"warnings": self.coordinator.data.get("filament_warnings") or []}
