# Raspberry Pi Connect for Home Assistant

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Togarriapa/ha-pi-connect/main/custom_components/pi_connect/brand/dark_logo.png">
  <img src="https://raw.githubusercontent.com/Togarriapa/ha-pi-connect/main/custom_components/pi_connect/brand/logo.png" alt="Raspberry Pi Connect logo" height="96">
</picture>

[![Add to my Home Assistant](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Togarriapa&repository=ha-pi-connect&category=integration)

[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-togarriapa-FFDD00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/togarriapa)

Unofficial custom integration that shows the Raspberry Pis in your [Raspberry Pi Connect](https://connect.raspberrypi.com) account in Home Assistant. Each Pi becomes a device (model, revision/memory, serial number and OS from Connect) with:

| Entity | What it shows |
|---|---|
| Online | Whether Connect sees the Pi right now. Attributes `device_url`, `screen_sharing_url` and `remote_shell_url` link to the device page and to the screen-sharing and remote-shell session pages, for dashboard links |
| Last seen | When Connect last saw it (the time of the last check while it is online) |
| Connect client | Read-only update entity: the `rpi-connect` version on the Pi, and the newer one when Connect offers it ("Version X available"); release notes link to the Connect update guide |
| Operating system, Kernel architecture, Daemon architecture | Diagnostic sensors read from the device page (unknown when a row is missing) |
| Screen sharing allowed, Remote shell allowed | Diagnostic: what the Pi allows |

The account also gets a **Raspberry Pi Connect** service device with a **Devices online** sensor (number online; attributes `total` and `devices` with each Pi's name and state).

It checks the device list every 5 minutes and each Pi's own page at most once an hour. The integration never signs a Pi out or deletes it, and cannot install updates (personal accounts have no such action).

Example dashboard link (Markdown card):

```yaml
type: markdown
content: >
  [Screen sharing]({{ state_attr('binary_sensor.pi_docker_online', 'screen_sharing_url') }})
  | [Remote shell]({{ state_attr('binary_sensor.pi_docker_online', 'remote_shell_url') }})
```

If Connect ends the session, Home Assistant also raises a **Repairs** issue until you re-authenticate with a fresh cookie.

## Install

**HACS:** click **Add to my Home Assistant** above (or add `https://github.com/Togarriapa/ha-pi-connect` as a custom repository, type *Integration*), install **Raspberry Pi Connect**, restart Home Assistant.

**By hand:** copy `custom_components/pi_connect` into your Home Assistant `config/custom_components/` folder and restart.

Then: *Settings → Devices & services → Add integration → Raspberry Pi Connect*. It asks for the `_connect_session` cookie:

1. Sign in at https://connect.raspberrypi.com in a browser.
2. Open the developer tools (F12) → *Application* (Chrome/Edge) or *Storage* (Firefox) → *Cookies* → `https://connect.raspberrypi.com`.
3. Copy the value of `_connect_session` and paste it into Home Assistant.

## How it works and its limits

- Personal Connect accounts have no API (the management API is for paid Organisation accounts), so it reads the website's own pages (`/devices` and `/devices/<id>`). Not an official API; a site redesign breaks it until the parser is updated.
- It cannot sign in by itself: Raspberry Pi ID's sign-in form has a Cloudflare Turnstile bot check. It reuses your browser's session cookie and saves the newer one each time Connect sends it. When Connect ends the session anyway, Home Assistant shows a re-authenticate prompt for a fresh cookie.
- The cookie is stored in Home Assistant's config entry, like any integration login. Anyone with it can use your Connect account (including remote shell) until the session ends, so treat it like a password.
- Model, serial and OS are re-read from each Pi's page once an hour (and the device entry updated); a Pi added to Connect later appears after reloading the integration.
- Organisation accounts have an official management API, but it reports no online state, last seen time or Connect client version, so it cannot drive these entities and is not supported.
- The update entity only reports; update the client on the Pi (`sudo apt update && sudo apt full-upgrade`).
- If the devices page parses to zero devices while the last refresh had some (for example Raspberry Pi changed the page layout), the refresh fails with a clear message instead of removing your devices. Reload the integration to accept a genuinely empty account.

## Test

```
python -m pytest -q tests
```

Checks the HTML parsing, the hourly detail cache and error handling offline against saved copies of the pages (needs `aiohttp` and `pytest`).

## Support

If this integration saves you time, you can [buy me a coffee](https://buymeacoffee.com/togarriapa). Thank you!

## License

MIT, see [LICENSE](LICENSE).
