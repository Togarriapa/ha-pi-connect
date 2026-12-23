"""Per Pi: when Connect last saw it."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import PiConnectConfigEntry
from .entity import PiConnectEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: PiConnectConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(LastSeenSensor(coordinator, device_id) for device_id in coordinator.data)


class LastSeenSensor(PiConnectEntity, SensorEntity):
    _attr_translation_key = "last_seen"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, "last_seen")

    @property
    def native_value(self) -> datetime | None:
        return self.device["last_seen"]
