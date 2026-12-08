"""DataUpdateCoordinator for the Bestelltool integration."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    BestelltoolApiClient,
    BestelltoolApiError,
    BestelltoolAuthError,
    BestelltoolConnectionError,
    BestelltoolStatus,
)
from .const import DEFAULT_SCAN_INTERVAL, NAME

if TYPE_CHECKING:
    from . import BestelltoolRuntimeData

_LOGGER = logging.getLogger(__name__)


class BestelltoolCoordinator(DataUpdateCoordinator[BestelltoolStatus]):
    """Fetch the Bestelltool status every minute and on webhook push."""

    config_entry: ConfigEntry
    runtime_data: BestelltoolRuntimeData

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: BestelltoolApiClient,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{NAME} ({entry.title})",
            update_interval=DEFAULT_SCAN_INTERVAL,
        )
        self.client = client

    async def _async_update_data(self) -> BestelltoolStatus:
        """Fetch the latest status from the Bestelltool server."""
        try:
            return await self.client.async_get_status()
        except BestelltoolAuthError as err:
            raise UpdateFailed("Bestelltool rejected the API token") from err
        except (BestelltoolConnectionError, BestelltoolApiError) as err:
            raise UpdateFailed(f"Error communicating with Bestelltool: {err}") from err
