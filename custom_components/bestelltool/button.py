"""Button platform for the Workprint integration."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import WorkprintError
from .const import DOMAIN
from .coordinator import WorkprintCoordinator
from .entity import WorkprintEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Workprint button."""
    coordinator: WorkprintCoordinator = hass.data[DOMAIN][entry.entry_id].coordinator
    async_add_entities([WorkprintStartNextPrintButton(coordinator, entry)])


class WorkprintStartNextPrintButton(WorkprintEntity, ButtonEntity):
    """Button that starts the next print in the queue."""

    _attr_translation_key = "start_next_print"
    _attr_icon = "mdi:play-circle-outline"

    def __init__(
        self,
        coordinator: WorkprintCoordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the button."""
        super().__init__(coordinator, entry, "start_next_print")

    async def async_press(self) -> None:
        """Start the next print."""
        try:
            await self.coordinator.client.async_start_next_print()
        except WorkprintError as err:
            raise HomeAssistantError(f"Could not start the next Workprint print: {err}") from err

        await self.coordinator.async_request_refresh()
