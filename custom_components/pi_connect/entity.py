"""Shared base: one HA device per Pi in Connect, plus one for the account."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import SITE
from .const import DOMAIN


def pi_device_info(device_id: str, device: dict[str, Any]) -> DeviceInfo:
    details = device.get("details", {})
    return DeviceInfo(
        identifiers={(DOMAIN, device_id)},
        name=device["name"],
        manufacturer="Raspberry Pi",
        model=details.get("model"),
        hw_version=details.get("hw_version"),
        serial_number=details.get("serial"),
        sw_version=details.get("os"),
        configuration_url=f"{SITE}/devices/{device_id}",
    )


class PiConnectEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, device_id: str, key: str) -> None:
        super().__init__(coordinator)
        self.device_id = device_id
        self._attr_unique_id = f"{device_id}_{key}"
        self._attr_device_info = pi_device_info(device_id, coordinator.data[device_id])

    @property
    def device(self) -> dict[str, Any]:
        return self.coordinator.data[self.device_id]

    @property
    def available(self) -> bool:
        # A Pi removed from Connect stays in HA as unavailable until deleted there.
        return super().available and self.device_id in self.coordinator.data
