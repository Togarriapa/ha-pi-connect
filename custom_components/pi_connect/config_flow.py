"""Set up Pi Connect with the session cookie of a browser sign-in."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .api import ApiError, AuthError, PiConnectClient
from .const import CONF_COOKIE, DOMAIN

SCHEMA = vol.Schema({vol.Required(CONF_COOKIE): str})


async def _check(cookie: str) -> tuple[str | None, str]:
    """Return (error key or None, the newest cookie)."""
    async with aiohttp.ClientSession(cookie_jar=aiohttp.DummyCookieJar()) as session:
        client = PiConnectClient(session, cookie)
        try:
            await client.check()
        except AuthError:
            return "invalid_auth", client.cookie
        except ApiError:
            return "cannot_connect", client.cookie
        return None, client.cookie


class PiConnectConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            error, cookie = await _check(user_input[CONF_COOKIE])
            if error:
                errors["base"] = error
            else:
                return self.async_create_entry(title="Raspberry Pi Connect", data={CONF_COOKIE: cookie})
        return self.async_show_form(
            step_id="user", data_schema=SCHEMA, errors=errors,
            description_placeholders={"url": "https://connect.raspberrypi.com"},
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            error, cookie = await _check(user_input[CONF_COOKIE])
            if error:
                errors["base"] = error
            else:
                return self.async_update_reload_and_abort(
                    self._get_reauth_entry(), data={CONF_COOKIE: cookie}
                )
        return self.async_show_form(step_id="reauth_confirm", data_schema=SCHEMA, errors=errors)
