"""Diagnostics: the device list with cookie, serials and ids redacted."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import PiConnectConfigEntry
from .const import CONF_COOKIE

TO_REDACT = {CONF_COOKIE, "token", "serial", "id"}


def redact_devices(devices: dict[str, dict]) -> list[dict[str, Any]]:
    """Pure part: ids are keys of the coordinator dict, so they are dropped for a list index."""
    out = []
    for device in devices.values():
        item = dict(device)
        item["last_seen"] = item["last_seen"].isoformat() if item.get("last_seen") else None
        out.append(async_redact_data(item, TO_REDACT))
    return out


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: PiConnectConfigEntry
) -> dict[str, Any]:
    return {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "devices": redact_devices(entry.runtime_data.data or {}),
    }
