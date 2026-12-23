"""Raspberry Pi Connect devices in Home Assistant."""

from __future__ import annotations

from datetime import timedelta
import logging

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import device_registry as dr, issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import SITE, ApiError, AuthError, PiConnectClient
from .const import CONF_COOKIE, DOMAIN, ISSUE_SESSION_EXPIRED

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR, Platform.UPDATE]

type PiConnectConfigEntry = ConfigEntry[DataUpdateCoordinator[dict[str, dict]]]


async def async_setup_entry(hass: HomeAssistant, entry: PiConnectConfigEntry) -> bool:
    # Own session with no cookie jar: the client sends the cookie itself.
    session = async_create_clientsession(hass, cookie_jar=aiohttp.DummyCookieJar())
    client = PiConnectClient(session, entry.data[CONF_COOKIE])

    async def update() -> dict[str, dict]:
        try:
            devices = await client.fetch_devices()
        except AuthError as err:
            ir.async_create_issue(
                hass, DOMAIN, f"{ISSUE_SESSION_EXPIRED}_{entry.entry_id}",
                is_fixable=False, severity=ir.IssueSeverity.ERROR,
                translation_key=ISSUE_SESSION_EXPIRED, learn_more_url=SITE,
            )
            raise ConfigEntryAuthFailed(str(err)) from err
        except ApiError as err:
            raise UpdateFailed(str(err)) from err
        finally:
            if client.cookie != entry.data[CONF_COOKIE]:
                hass.config_entries.async_update_entry(
                    entry, data={**entry.data, CONF_COOKIE: client.cookie}
                )
        if not devices and coordinator.data:
            raise UpdateFailed("Pi Connect page parsed to 0 devices; the page layout may have changed")
        ir.async_delete_issue(hass, DOMAIN, f"{ISSUE_SESSION_EXPIRED}_{entry.entry_id}")
        registry = dr.async_get(hass)
        registered = {
            ident[1]: reg
            for reg in dr.async_entries_for_config_entry(registry, entry.entry_id)
            for ident in reg.identifiers
            if ident[0] == DOMAIN
        }
        for device_id, device in devices.items():
            # Model/OS are re-read hourly, so keep the registry current (None never overwrites).
            details = device.get("details", {})
            updates = {
                "model": details.get("model"),
                "hw_version": details.get("hw_version"),
                "serial_number": details.get("serial"),
                "sw_version": details.get("os"),
            }
            if reg := registered.get(device_id):
                registry.async_update_device(reg.id, **{k: v for k, v in updates.items() if v})
        now = dt_util.utcnow()
        for device in devices.values():
            if device["online"]:
                device["last_seen"] = now  # the site writes "Online" instead of a time
        return devices

    coordinator = DataUpdateCoordinator(
        hass,
        _LOGGER,
        config_entry=entry,
        name=DOMAIN,
        update_method=update,
        update_interval=timedelta(minutes=5),
    )
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: PiConnectConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: PiConnectConfigEntry) -> None:
    ir.async_delete_issue(hass, DOMAIN, f"{ISSUE_SESSION_EXPIRED}_{entry.entry_id}")
