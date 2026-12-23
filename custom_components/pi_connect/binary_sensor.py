"""Per Pi: online (with the session links as attributes), and whether screen sharing and remote shell are allowed."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import PiConnectConfigEntry
from .api import SITE, session_urls
from .entity import PiConnectEntity

SENSORS = (
    BinarySensorEntityDescription(
        key="online", translation_key="online", device_class=BinarySensorDeviceClass.CONNECTIVITY
    ),
    BinarySensorEntityDescription(
        key="screen_sharing", translation_key="screen_sharing", entity_category=EntityCategory.DIAGNOSTIC
    ),
    BinarySensorEntityDescription(
        key="remote_shell", translation_key="remote_shell", entity_category=EntityCategory.DIAGNOSTIC
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: PiConnectConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    # shortcut: Pis added to Connect later appear after reloading the integration.
    coordinator = entry.runtime_data
    async_add_entities(
        PiConnectBinarySensor(coordinator, device_id, desc)
        for device_id in coordinator.data
        for desc in SENSORS
    )


class PiConnectBinarySensor(PiConnectEntity, BinarySensorEntity):
    def __init__(self, coordinator, device_id: str, description: BinarySensorEntityDescription) -> None:
        super().__init__(coordinator, device_id, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool:
        return self.device[self.entity_description.key]

    @property
    def extra_state_attributes(self) -> dict[str, str] | None:
        # Links for dashboards; opening them uses the user's own browser sign-in. Never sign-out/delete.
        if self.entity_description.key != "online":
            return None
        return {"device_url": f"{SITE}/devices/{self.device_id}", **session_urls(self.device_id)}
