"""Shared base: one HA device per Pi in Connect."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import SITE
from .const import DOMAIN


class PiConnectEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, device_id: str, key: str) -> None:
        super().__init__(coordinator)
        self.device_id = device_id
        self._attr_unique_id = f"{device_id}_{key}"
        device = coordinator.data[device_id]
        details = device.get("details", {})
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            name=device["name"],
            manufacturer="Raspberry Pi",
            model=details.get("Model"),
            serial_number=details.get("Serial number"),
            sw_version=details.get("Operating system"),
            configuration_url=f"{SITE}/devices/{device_id}",
        )

    @property
    def device(self) -> dict[str, Any]:
        return self.coordinator.data[self.device_id]

    @property
    def available(self) -> bool:
        # A Pi removed from Connect stays in HA as unavailable until deleted there.
        return super().available and self.device_id in self.coordinator.data
