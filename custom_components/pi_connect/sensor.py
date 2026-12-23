"""Per Pi: last seen, OS and architectures. Per account: how many Pis are online."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import PiConnectConfigEntry
from .api import SITE
from .const import DOMAIN
from .entity import PiConnectEntity

# keys of device["details"] that get a diagnostic sensor (also the unique_id suffix)
DETAIL_SENSORS = ("os", "kernel_architecture", "daemon_architecture")


async def async_setup_entry(
    hass: HomeAssistant, entry: PiConnectConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    entities: list[SensorEntity] = [AccountOnlineSensor(coordinator, entry)]
    for device_id in coordinator.data:
        entities.append(LastSeenSensor(coordinator, device_id))
        entities.extend(DetailSensor(coordinator, device_id, key) for key in DETAIL_SENSORS)
    async_add_entities(entities)


class LastSeenSensor(PiConnectEntity, SensorEntity):
    _attr_translation_key = "last_seen"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, "last_seen")

    @property
    def native_value(self) -> datetime | None:
        return self.device["last_seen"]


class DetailSensor(PiConnectEntity, SensorEntity):
    """OS or architecture read from the device page; unknown when the row is missing."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, device_id: str, key: str) -> None:
        super().__init__(coordinator, device_id, key)
        self._attr_translation_key = key

    @property
    def native_value(self) -> str | None:
        return self.device.get("details", {}).get(self._attr_translation_key)


class AccountOnlineSensor(CoordinatorEntity, SensorEntity):
    """Pis online, with the total and the device list as attributes."""

    _attr_has_entity_name = True
    _attr_translation_key = "devices_online"
    _attr_icon = "mdi:raspberry-pi"

    def __init__(self, coordinator, entry: PiConnectConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_devices_online"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Raspberry Pi Connect",
            manufacturer="Raspberry Pi",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=f"{SITE}/devices",
        )

    @property
    def native_value(self) -> int:
        return sum(d["online"] for d in self.coordinator.data.values())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        devices = self.coordinator.data.values()
        return {
            "total": len(devices),
            "devices": [{"name": d["name"], "online": d["online"]} for d in devices],
        }
