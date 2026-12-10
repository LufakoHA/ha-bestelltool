"""DataUpdateCoordinator for the Workprint integration."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    WorkprintApiClient,
    WorkprintApiError,
    WorkprintAuthError,
    WorkprintConnectionError,
    WorkprintStatus,
)
from .const import DEFAULT_SCAN_INTERVAL, NAME

if TYPE_CHECKING:
    from . import WorkprintRuntimeData

_LOGGER = logging.getLogger(__name__)


class WorkprintCoordinator(DataUpdateCoordinator[WorkprintStatus]):
    """Fetch the Workprint status every minute and on webhook push."""

    config_entry: ConfigEntry
    runtime_data: WorkprintRuntimeData

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: WorkprintApiClient,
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

    async def _async_update_data(self) -> WorkprintStatus:
        """Fetch the latest status from the Workprint server."""
        try:
            return await self.client.async_get_status()
        except WorkprintAuthError as err:
            raise UpdateFailed("Workprint rejected the API token") from err
        except (WorkprintConnectionError, WorkprintApiError) as err:
            raise UpdateFailed(f"Error communicating with Workprint: {err}") from err
