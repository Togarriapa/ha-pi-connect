"""Offline tests of the Connect client. Run: python -m pytest -q tests (needs aiohttp, pytest)."""

import asyncio
from datetime import datetime, timezone
from pathlib import Path
import sys

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "custom_components" / "pi_connect"))
import api  # noqa: E402
from api import clean_cookie, parse_details, parse_devices  # noqa: E402

LIST = (HERE / "fixtures" / "devices.html").read_text(encoding="utf-8")
DETAIL = (HERE / "fixtures" / "device_detail.html").read_text(encoding="utf-8")
OLD_DETAIL = (HERE / "fixtures" / "device.html").read_text(encoding="utf-8")
DOCKER = "11111111-1111-4111-8111-111111111111"
CARD = "33333333-3333-4333-8333-333333333333"


def test_parse_devices():
    docker, card = parse_devices(LIST)
    assert docker == {
        "id": DOCKER, "name": "PI-Docker", "online": True, "last_seen": None,
        "version": "2.16.0", "latest_version": None, "screen_sharing": True, "remote_shell": True,
    }
    assert card == {
        "id": CARD, "name": "PI-OS-Card & Co", "online": False,
        "last_seen": datetime(2026, 8, 17, 15, 12, 32, tzinfo=timezone.utc),
        "version": "2.6.1", "latest_version": "2.16.0", "screen_sharing": False, "remote_shell": False,
    }
    assert parse_devices("<html>sign in</html>") == []


def test_update_available():
    docker, card = parse_devices(LIST)
    assert api.latest_version(card) == "2.16.0"  # "Version 2.16.0 available" button
    assert api.latest_version(docker) == "2.16.0"  # nothing offered: equals installed
    assert api.latest_version({"version": None, "latest_version": None}) is None


def test_parse_details_old_fixture():
    details = parse_details(OLD_DETAIL)
    assert details["Serial number"] == "0000000000abcdef"
    assert details["Model"] == "Raspberry Pi 5 rev 1.1 (16 GB)"
    assert details["Last seen"] == "Online"


def test_detail_page():
    raw = parse_details(DETAIL)
    assert raw["Kernel architecture"] == "aarch64"
    assert raw["Daemon architecture"] == "arm64"
    assert api.normalize_details(raw) == {
        "model": "Raspberry Pi 5", "hw_version": "rev 1.1, 16 GB", "serial": "0000000000000001",
        "os": "Raspberry Pi OS 13 (Trixie)", "kernel_architecture": "aarch64", "daemon_architecture": "arm64",
    }


def test_missing_rows_tolerated():
    assert api.normalize_details({}) == dict.fromkeys(
        ("model", "hw_version", "serial", "os", "kernel_architecture", "daemon_architecture")
    )
    assert api.normalize_details(parse_details(OLD_DETAIL))["daemon_architecture"] is None
    only_model = api.normalize_details({"Model": "Raspberry Pi Zero W"})
    assert (only_model["model"], only_model["hw_version"]) == ("Raspberry Pi Zero W", None)
    assert api.normalize_details({"Model": "Raspberry Pi 4 Model B (4 GB)"})["hw_version"] == "4 GB"
    assert api.normalize_details({"Model": "Raspberry Pi 4 Model B rev 1.5"})["hw_version"] == "rev 1.5"


def test_session_urls():
    urls = api.session_urls("abc")
    assert urls["screen_sharing_url"].endswith("/devices/abc/screen-sharing-session")
    assert urls["remote_shell_url"].endswith("/devices/abc/remote-shell-session")


def test_clean_cookie():
    assert clean_cookie(" abc%3D--def ") == "abc%3D--def"
    assert clean_cookie("_connect_session=abc--def;") == "abc--def"


# --- client with a fake session ---------------------------------------------------------------

class FakeResp:
    def __init__(self, status=200, text="", location=None):
        self.status, self._text = status, text
        self.headers = {"Location": location} if location else {}
        self.cookies = {}

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def text(self):
        return self._text


class FakeSession:
    """routes: path -> FakeResp, or an exception instance to raise."""

    def __init__(self, routes):
        self.routes, self.calls = routes, []

    def get(self, url, **kwargs):
        path = url.removeprefix(api.SITE)
        self.calls.append(path)
        out = self.routes[path]
        if isinstance(out, Exception):
            raise out
        return out


class Clock:
    t = 0.0

    def __call__(self):
        return self.t


def make(routes):
    session, clock = FakeSession(routes), Clock()
    return api.PiConnectClient(session, "abc", clock=clock), session, clock


def test_details_cached_for_an_hour():
    routes = {"/devices": FakeResp(text=LIST), f"/devices/{DOCKER}": FakeResp(text=DETAIL),
              f"/devices/{CARD}": FakeResp(text=OLD_DETAIL)}
    client, session, clock = make(routes)
    first = asyncio.run(client.fetch_devices())
    assert first[DOCKER]["details"]["os"] == "Raspberry Pi OS 13 (Trixie)"
    assert first[CARD]["details"]["serial"] == "0000000000abcdef"
    assert session.calls.count(f"/devices/{DOCKER}") == 1

    clock.t = api.DETAILS_TTL - 1  # still fresh: only the list is read
    asyncio.run(client.fetch_devices())
    assert session.calls.count(f"/devices/{DOCKER}") == 1
    assert session.calls.count("/devices") == 2

    clock.t = api.DETAILS_TTL  # expired: read again
    asyncio.run(client.fetch_devices())
    assert session.calls.count(f"/devices/{DOCKER}") == 2


def test_detail_failure_keeps_stale_and_retries():
    routes = {"/devices": FakeResp(text=LIST), f"/devices/{DOCKER}": FakeResp(text=DETAIL),
              f"/devices/{CARD}": FakeResp(text=OLD_DETAIL)}
    client, session, clock = make(routes)
    asyncio.run(client.fetch_devices())
    clock.t = api.DETAILS_TTL
    routes[f"/devices/{DOCKER}"] = FakeResp(status=500)
    got = asyncio.run(client.fetch_devices())
    assert got[DOCKER]["details"]["model"] == "Raspberry Pi 5"  # stale kept
    clock.t += 1  # not cached as fresh: tries again
    asyncio.run(client.fetch_devices())
    assert session.calls.count(f"/devices/{DOCKER}") == 3


def test_detail_failure_without_cache_gives_empty_details():
    routes = {"/devices": FakeResp(text=LIST), f"/devices/{DOCKER}": FakeResp(status=500),
              f"/devices/{CARD}": FakeResp(text=OLD_DETAIL)}
    client, _, _ = make(routes)
    got = asyncio.run(client.fetch_devices())
    assert got[DOCKER]["details"]["model"] is None
    assert got[CARD]["details"]["model"] == "Raspberry Pi 5"


def test_detail_auth_error_propagates():
    routes = {"/devices": FakeResp(text=LIST), f"/devices/{DOCKER}": FakeResp(status=302, location="/sign-in"),
              f"/devices/{CARD}": FakeResp(text=OLD_DETAIL)}
    client, _, _ = make(routes)
    with pytest.raises(api.AuthError):
        asyncio.run(client.fetch_devices())


@pytest.mark.parametrize("status,expected", [(302, api.AuthError), (307, api.AuthError),
                                             (401, api.AuthError), (500, api.ApiError)])
def test_status_mapping(status, expected):
    client, _, _ = make({"/devices": FakeResp(status=status, location="/sign-in")})
    with pytest.raises(expected) as err:
        asyncio.run(client._get("/devices"))
    assert (type(err.value) is api.AuthError) == (expected is api.AuthError)


def test_network_error_is_api_error():
    import aiohttp

    client, _, _ = make({"/devices": aiohttp.ClientError("boom")})
    with pytest.raises(api.ApiError):
        asyncio.run(client._get("/devices"))


def test_newest_cookie_kept():
    resp = FakeResp(text="x")
    resp.cookies = {api.COOKIE: type("C", (), {"value": "newer"})()}
    client, _, _ = make({"/devices": resp})
    asyncio.run(client._get("/devices"))
    assert client.cookie == "newer"
