# Raspberry Pi Connect for Home Assistant

[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-togarriapa-FFDD00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/togarriapa)

Unofficial custom integration that shows the Raspberry Pis in your [Raspberry Pi Connect](https://connect.raspberrypi.com) account in Home Assistant. Each Pi becomes a device (model, serial number and OS from Connect) with:

| Entity | What it shows |
|---|---|
| Online | Whether Connect sees the Pi right now |
| Last seen | When Connect last saw it (the time of the last check while it is online) |
| Connect client | Update entity: the `rpi-connect` version on the Pi, and the newer one when Connect offers it |
| Screen sharing allowed, Remote shell allowed | Diagnostic: what the Pi allows |

It checks every 5 minutes.

## Install

**HACS:** add `https://github.com/Togarriapa/ha-pi-connect` as a custom repository (type *Integration*), install **Raspberry Pi Connect**, restart Home Assistant.

**By hand:** copy `custom_components/pi_connect` into your Home Assistant `config/custom_components/` folder and restart.

Then: *Settings → Devices & services → Add integration → Raspberry Pi Connect*. It asks for the `_connect_session` cookie:

1. Sign in at https://connect.raspberrypi.com in a browser.
2. Open the developer tools (F12) → *Application* (Chrome/Edge) or *Storage* (Firefox) → *Cookies* → `https://connect.raspberrypi.com`.
3. Copy the value of `_connect_session` and paste it into Home Assistant.

## How it works and its limits

- Personal Connect accounts have no API (the management API is for paid Organisation accounts), so it reads the website's own pages (`/devices` and `/devices/<id>`). Not an official API; a site redesign breaks it until the parser is updated.
- It cannot sign in by itself: Raspberry Pi ID's sign-in form has a Cloudflare Turnstile bot check. It reuses your browser's session cookie and saves the newer one each time Connect sends it. When Connect ends the session anyway, Home Assistant shows a re-authenticate prompt for a fresh cookie.
- The cookie is stored in Home Assistant's config entry, like any integration login. Anyone with it can use your Connect account (including remote shell) until the session ends, so treat it like a password.
- Model, serial and OS are read once per Pi when Home Assistant starts; a Pi added to Connect later appears after reloading the integration.
- The update entity only reports; update the client on the Pi (`sudo apt update && sudo apt full-upgrade`).
- If the devices page parses to zero devices while the last refresh had some (for example Raspberry Pi changed the page layout), the refresh fails with a clear message instead of removing your devices. Reload the integration to accept a genuinely empty account.

## Test

```
python tests/test_api.py
```

Checks the HTML parsing offline against saved copies of the pages (needs `aiohttp`).

## Support

If this integration saves you time, you can [buy me a coffee](https://buymeacoffee.com/togarriapa). Thank you!

## License

MIT, see [LICENSE](LICENSE).
