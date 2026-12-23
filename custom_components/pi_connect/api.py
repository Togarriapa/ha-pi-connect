"""Small async client for Raspberry Pi Connect (connect.raspberrypi.com).

No Home Assistant imports, so it can be tested on its own. Personal accounts have no API
(the management API is for paid Organisation accounts), so this reads the same HTML pages
as the website (checked 2026-12). Signing in goes through Raspberry Pi ID, whose form has a
Cloudflare Turnstile check, so the client never logs in: it reuses the `_connect_session`
cookie of a browser sign-in and keeps the newest one Connect sends back.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
import html
import re
import time

import aiohttp

SITE = "https://connect.raspberrypi.com"
COOKIE = "_connect_session"
TIMEOUT = aiohttp.ClientTimeout(total=30)
DETAILS_TTL = 3600  # seconds between reads of a device page

_ROW = re.compile(r"<tr\b.*?</tr>", re.S)
_CELL = re.compile(r"<td\b.*?</td>", re.S)
_LINK = re.compile(r'href="/devices/([0-9a-f-]{36})"[^>]*>(.*?)</a>', re.S)
_VERSION = re.compile(r"\d+(?:\.\d+)+")
_UPDATE = re.compile(r'title="Version ([\d.]+) available"')
_TIME = re.compile(r'<time\b[^>]*datetime="([^"]+)"')
_PAIR = re.compile(r"<dt\b[^>]*>(.*?)</dt>\s*<dd\b[^>]*>(.*?)</dd>", re.S)
_TAG = re.compile(r"<[^>]+>")
_MODEL = re.compile(r"^(?P<model>.*?)(?: rev (?P<rev>\S+))?(?: \((?P<mem>[^)]+)\))?$")


class ApiError(Exception):
    """Connect could not be read."""


class AuthError(ApiError):
    """The session cookie no longer signs in."""


def _text(fragment: str) -> str:
    return " ".join(html.unescape(_TAG.sub(" ", fragment)).split())


def parse_devices(page: str) -> list[dict]:
    """Rows of the /devices table: one dict per device."""
    devices = []
    for row in _ROW.findall(page):
        cells = _CELL.findall(row)
        link = _LINK.search(row)
        if len(cells) < 3 or not link:
            continue  # the header row has <th> cells only
        version = _VERSION.search(_text(cells[1]))
        update = _UPDATE.search(cells[1])
        seen = _TIME.search(cells[2])
        devices.append({
            "id": link.group(1),
            "name": _text(link.group(2)),
            "online": "Online" in _text(cells[2]).split(),
            "last_seen": datetime.fromisoformat(seen.group(1).replace("Z", "+00:00")) if seen else None,
            "version": version.group(0) if version else None,
            "latest_version": update.group(1) if update else None,
            "screen_sharing": 'title="Screen sharing is allowed"' in cells[0],
            "remote_shell": 'title="Remote shell access is allowed"' in cells[0],
        })
    return devices


def parse_details(page: str) -> dict[str, str]:
    """The label/value list of a /devices/<id> page, e.g. {"Model": "Raspberry Pi 5 rev 1.1 (16 GB)"}."""
    return {_text(k): _text(v) for k, v in _PAIR.findall(page)}


def normalize_details(raw: dict[str, str]) -> dict[str, str | None]:
    """Pick what the integration uses from a detail page; rows that are missing become None."""
    match = _MODEL.match(raw.get("Model", ""))
    model = (match["model"] or None) if match else None
    hw = ", ".join(x for x in (f"rev {match['rev']}" if match and match["rev"] else None,
                               match["mem"] if match else None) if x) or None
    return {
        "model": model,
        "hw_version": hw,
        "serial": raw.get("Serial number") or None,
        "os": raw.get("Operating system") or None,
        "kernel_architecture": raw.get("Kernel architecture") or None,
        "daemon_architecture": raw.get("Daemon architecture") or None,
    }


def latest_version(device: dict) -> str | None:
    """The offered newer Connect client, or the installed one when none is offered."""
    return device["latest_version"] or device["version"]


def session_urls(device_id: str) -> dict[str, str]:
    """Pages that open a screen-sharing or remote-shell session (the user's own browser sign-in is used)."""
    return {
        "screen_sharing_url": f"{SITE}/devices/{device_id}/screen-sharing-session",
        "remote_shell_url": f"{SITE}/devices/{device_id}/remote-shell-session",
    }


class PiConnectClient:
    def __init__(
        self, session: aiohttp.ClientSession, cookie: str, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._session = session
        self.cookie = clean_cookie(cookie)
        self._clock = clock
        self._details: dict[str, tuple[float, dict]] = {}  # device id -> (read at, details)

    async def _get(self, path: str) -> str:
        try:
            async with self._session.get(
                SITE + path,
                headers={"Cookie": f"{COOKIE}={self.cookie}"},
                allow_redirects=False,
                timeout=TIMEOUT,
            ) as resp:
                fresh = resp.cookies.get(COOKIE)
                if fresh is not None and fresh.value:
                    self.cookie = fresh.value  # Rails re-issues the cookie; keep the newest
                if resp.status in (301, 302, 303, 307, 308, 401):
                    raise AuthError(f"Connect sent us to {resp.headers.get('Location', 'sign-in')}")
                if resp.status != 200:
                    raise ApiError(f"Connect answered HTTP {resp.status} for {path}")
                return await resp.text()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise ApiError(f"Could not reach Connect: {err}") from err

    async def check(self) -> None:
        """Raise AuthError if the cookie does not sign in."""
        await self._get("/devices")

    async def fetch_devices(self) -> dict[str, dict]:
        devices = parse_devices(await self._get("/devices"))
        now = self._clock()
        for device in devices:
            cached = self._details.get(device["id"])
            if cached is None or now - cached[0] >= DETAILS_TTL:
                try:
                    page = await self._get(f"/devices/{device['id']}")
                except AuthError:
                    raise
                except ApiError:
                    pass  # keep the old details (if any) and try again on the next poll
                else:
                    cached = self._details[device["id"]] = (now, normalize_details(parse_details(page)))
            device["details"] = cached[1] if cached else normalize_details({})
        return {d["id"]: d for d in devices}


def clean_cookie(value: str) -> str:
    """Accept the bare value or a pasted `_connect_session=...` pair."""
    value = value.strip().rstrip(";").strip('"')
    return value.split("=", 1)[1] if value.startswith(COOKIE + "=") else value
