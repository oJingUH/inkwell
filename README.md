# Inkwell

**A calm, always-on personal dashboard for your tablet or desk — clock, weather, music, system stats, Hermes fleet + chat, and calendar in one dark, good-looking screen.**

![Inkwell home screen](docs/screenshots/ember-home.png)

## What it is

Inkwell is a tiny self-hosted dashboard that runs on your PC and opens in any browser on your tablet,
phone, or desktop. It shows:

- **Home** — big clock and date, local weather with a 5-day strip, now playing, system at a glance,
  and the Hermes fleet summary.
- **Music** — large album art, transport controls, seek bar, volume and a live spectrum (media cards need
  the optional PhoneBox agent on the same PC).
- **Fleet** — Hermes agents, live sessions and tasks.
- **Hermes** — chat with Hermes Agent (PIN protected), recent sessions, cron jobs and a dashboard link.
- **System** — CPU, GPU, RAM, disks, network, uptime and a 60-second history chart.
- **Calendar** — month view plus upcoming events from `events.json`.

It comes with **five themes** (Ember, Phosphor, Cyberdeck, Limewire, Mainframe) and Inky, a pixel-squid
mascot who lives on every page.

There is **no account, no cloud, no build step**. The server is plain Python standard library.

## Quick start

### Windows

1. Download `Inkwell-Setup-1.2.0.exe` from the **Releases** page.
2. Run it — it installs for your user only (no admin needed) and opens the dashboard in your browser.
3. If **Windows Firewall** asks, click **Allow** so tablets on your Wi-Fi can connect.
4. Inkwell starts with Windows (Startup shortcut). Use the Start Menu / Desktop shortcut to open it again.

### Android tablet or phone

1. Install `inkwell-x.y.apk` from **Releases** and open it.
2. Type the address Inkwell shows in its console, e.g. `http://192.168.1.20:8787`, then tap **Connect**.
3. USB alternative: run `adb reverse tcp:8787 tcp:8787` on the PC and use `http://127.0.0.1:8787`.

### macOS / Linux / manual run

```bash
python3 server.py --open
```

Only Python 3.9+ is needed — everything is stdlib. Pass `--port 8790` to use another port,
`--app` to prefer an Edge/Chrome app window, or `--pidfile FILE` to record the server PID.

## Using it

Six tabs along the bottom: **Home · Music · Fleet · Hermes · System · Calendar**.

- **Gear button** (top right) opens **Settings**:
  - **Appearance** — pick one of five themes; applied instantly and remembered per device.
  - **Behaviour** — toggle Inky's speech bubbles.
  - **Location** — type a city (`Austin` or `Austin, TX`) and hit **Save**; weather updates right away.
- **Hermes chat PIN** — on first run Inkwell generates a random 6-digit PIN, prints it once in the console
  (`[inkwell] chat PIN: 123456 (also in config.json)`) and writes it to `config.json` under `chat.pin`.
  Enter it once on the keypad; the browser remembers it on that device.

### Standalone vs PhoneBox-bridged mode

Inkwell works with **nothing else installed** (standalone). If the optional PhoneBox agent is running on
`http://127.0.0.1:8765`, Inkwell automatically uses it instead.

| Card / feature | Needs PhoneBox agent? | Needs Hermes Agent? |
|---|---|---|
| Clock, Weather, Calendar | No | No |
| System stats (CPU/RAM/GPU/disks/uptime) | No — local collector | No |
| Fleet / Hermes sessions & cron | Yes | For live data |
| Hermes chat | No | Yes (`hermes` CLI) |
| Music / Now Playing / volume | Yes | No |

Without the agent, System shows real local numbers (CPU, RAM, disks, GPU via nvidia-smi if present),
Media shows quiet empty states, and Fleet says Hermes isn't connected. Override the agent URL with the
`INKWELL_AGENT_URL` environment variable.

## Configuration

On first run Inkwell creates `config.json` from `config.default.json`:

```json
{
  "port": 8787,
  "unit": "F",
  "showSeconds": true,
  "mascot": { "enabled": true, "size": 160, "speech": true },
  "dashboardUrl": "",
  "weather": { "name": "Denver, CO", "lat": 39.739, "lon": -104.985, "unit": "F" },
  "chat": {
    "enabled": true,
    "profile": "default",
    "session": "inkwell-tablet",
    "pin": "123456",
    "timeoutSec": 240,
    "maxMessageChars": 2000
  }
}
```

- `port` — listening port (`--port` overrides it).
- `unit` / `weather.unit` — temperature display unit (`F` or `C`).
- `showSeconds` — ticking seconds on the home clock.
- `mascot.enabled` / `size` / `speech` — Inky on/off, sprite size, speech bubbles.
- `dashboardUrl` — optional link for the Hermes dashboard button.
- `weather.name/lat/lon` — location used by `/api/weather`; updated by Settings → Location.
- `chat.*` — Hermes chat enable flag, profile, named session, PIN, timeout and max message length.
- `events.json` — calendar events: `[{"date":"2026-12-25","title":"Dinner","time":"18:00"}]`.

## Troubleshooting

- **Tablet can't connect** — make sure the tablet is on the same Wi-Fi and the PC's firewall allows Python
  (or Inkwell) on private networks. The console prints the exact URL to type.
- **Wrong IP / address changed** — check the address printed at startup; home routers can reassign IPs.
- **Port already in use** — run `python server.py --port 8788` (or change `"port"` in `config.json`).
- **Forgot the PIN** — it's in `config.json` under `chat.pin`; the console also prints it when generated.
- **Themes won't change** — reload the page once (Ctrl+F5); the service worker caches the app shell.
- **Weather unavailable** — Inkwell needs internet access to open-meteo.com.

## Development

- Run from source: `python server.py --port 8790` (everything is in `server.py` and `public/`).
- Android app: see `android/`.
- Windows installer: `python installer/build.py` (uses Inno Setup 6; bundles embeddable Python 3.12.7
  and writes `dist/Inkwell-Setup-1.2.0.exe`).
- Design specs and build notes: `docs/dev/`.
- The local collector and server are stdlib-only; no pip packages required at runtime.

## Credits / licence

Built for a tablet on a desk. MIT licensed — see [LICENSE](LICENSE). © 2026 Squid.
