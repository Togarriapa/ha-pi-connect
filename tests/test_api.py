"""Offline checks of the HTML parsing. Run: python tests/test_api.py (needs aiohttp)."""

from datetime import datetime, timezone
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "custom_components" / "pi_connect"))
from api import clean_cookie, parse_details, parse_devices  # noqa: E402

devices = parse_devices((HERE / "fixtures" / "devices.html").read_text(encoding="utf-8"))
assert len(devices) == 2, devices

docker, card = devices
assert docker == {
    "id": "11111111-1111-4111-8111-111111111111", "name": "PI-Docker", "online": True,
    "last_seen": None, "version": "2.16.0", "latest_version": None,
    "screen_sharing": True, "remote_shell": True,
}, docker
assert card == {
    "id": "33333333-3333-4333-8333-333333333333", "name": "PI-OS-Card & Co", "online": False,
    "last_seen": datetime(2026, 8, 17, 15, 12, 32, tzinfo=timezone.utc),
    "version": "2.6.1", "latest_version": "2.16.0",
    "screen_sharing": False, "remote_shell": False,
}, card

details = parse_details((HERE / "fixtures" / "device.html").read_text(encoding="utf-8"))
assert details["Serial number"] == "0000000000abcdef"
assert details["Model"] == "Raspberry Pi 5 rev 1.1 (16 GB)"
assert details["Operating system"] == "Raspberry Pi OS 13 (Trixie)"
assert details["Last seen"] == "Online"
assert details["Data"] == "1 key/value pair"

assert parse_devices("<html>sign in</html>") == []
assert clean_cookie(" abc%3D--def ") == "abc%3D--def"
assert clean_cookie("_connect_session=abc--def;") == "abc--def"

# Session handling: a login redirect or 401 is AuthError; other statuses are plain ApiError
import asyncio  # noqa: E402

import aiohttp  # noqa: E402
from aiohttp import web  # noqa: E402
import api  # noqa: E402


async def check_auth() -> None:
    async def answer(request: web.Request) -> web.Response:
        status = int(request.query["s"])
        return web.Response(status=status, headers={"Location": "/sign-in"} if status in (302, 307) else {}, text="x")

    app = web.Application()
    app.router.add_get("/devices", answer)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    base = f"http://127.0.0.1:{site._server.sockets[0].getsockname()[1]}"
    async with aiohttp.ClientSession() as session:
        client = api.PiConnectClient(session, "abc")
        for status, expected in ((302, api.AuthError), (307, api.AuthError), (401, api.AuthError), (500, api.ApiError)):
            api.SITE = base
            try:
                await client._get(f"/devices?s={status}")
                raise AssertionError(f"{status} should raise")
            except expected as err:
                assert (type(err) is api.AuthError) == (expected is api.AuthError), (status, err)
    await runner.cleanup()


asyncio.run(check_auth())

print("ok")
