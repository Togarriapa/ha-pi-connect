"""Per Pi: the Connect client version, and whether Connect offers a newer one."""

from __future__ import annotations

from homeassistant.components.update import UpdateEntity, UpdateEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import PiConnectConfigEntry
from .api import latest_version
from .entity import PiConnectEntity

RELEASE_URL = "https://www.raspberrypi.com/documentation/services/connect.html#update"


async def async_setup_entry(
    hass: HomeAssistant, entry: PiConnectConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(ClientUpdate(coordinator, device_id) for device_id in coordinator.data)


class ClientUpdate(PiConnectEntity, UpdateEntity):
    """Read-only: personal accounts cannot install remotely; update on the Pi (apt)."""

    _attr_translation_key = "client"
    _attr_release_url = RELEASE_URL
    _attr_supported_features = UpdateEntityFeature(0)

    def __init__(self, coordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, "client")

    @property
    def installed_version(self) -> str | None:
        return self.device["version"]

    @property
    def latest_version(self) -> str | None:
        return latest_version(self.device)
