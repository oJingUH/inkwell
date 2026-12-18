# Inkwell

**A calm, always-on personal dashboard for your tablet or desk — clock, weather, music, system stats, Hermes fleet + chat, and calendar in one dark, good-looking screen.**

![Inkwell home screen](docs/screenshots/ember-home.png)

## What it is

Inkwell is a tiny self-hosted dashboard that runs on your PC and opens in any browser on your tablet,
phone, or desktop. It shows:

- **Home** — big clock and date, local weather with a 5-day strip, now playing, system at a glance,
  and the Hermes fleet summary.
- **Music** — large album art, transport controls, seek bar, volume and a live spectrum (needs the
  optional PhoneBox agent on the same PC; the spectrum animates whenever a track plays — live bands when
  available, a gentle animated fallback otherwise).
- **Fleet** — Hermes agents, live sessions and tasks.
- **Hermes** — chat with Hermes Agent (PIN protected), recent sessions, cron jobs and a dashboard link.
- **System** — CPU, GPU, RAM, disks, network, uptime and a 60-second history chart.
- **Calendar** — month view plus upcoming events from `events.json`.

It comes with **five themes** (Ember, Phosphor, Cyberdeck, Limewire, Mainframe) and **five pixel
companions** — Inky, Mochi, Bloop, Watt and Pip — one of whom lives on every page (pick your favourite in
Settings).

There is **no account, no cloud, no build step**. The server is plain Python standard library.

## Install

**You need:** a Windows 10/11 PC and (optionally) an Android phone or tablet on the same Wi-Fi. That's it —
the installer includes its own Python. No Windows PC? See [Run from source](#run-from-source-macos--linux--unix).

Everything you download is on the
**[Releases page](https://github.com/oJingUH/inkwell/releases/latest)**.

### 1. On your PC (Windows 10/11)

1. Download **`Inkwell-Setup-1.3.3.exe`** and run it.
   If Windows shows *"Windows protected your PC"*, click **More info → Run anyway** (the installer is not
   code-signed, so SmartScreen warns about every unknown app).
2. Click through the installer. It installs only for your user (no admin prompt) and keeps
   **"Start Inkwell with Windows"** ticked by default.
3. When it finishes, Inkwell starts and your browser opens the dashboard at **http://localhost:8787**.
   If the browser doesn't open, use **Start Menu → Inkwell**.
4. If **Windows Firewall** asks, click **Allow** (private networks) so your tablet can reach the PC.
5. A black Inkwell console window shows the two things you need next — the address for your tablet and
   your chat PIN:

   ```
   [inkwell] Inkwell v1.3.3 listening on 0.0.0.0:8787 (mode: standalone)
   [inkwell] Open on this PC: http://localhost:8787
   [inkwell] On your tablet/phone (same Wi-Fi): http://192.168.1.20:8787
   [inkwell] chat PIN: 123456 (also in config.json)
   ```

   Leave that window open (you can minimise it). Closing it stops Inkwell until you open it again from
   the Start Menu.

### 2. On your tablet or phone

**Android app (recommended):**

1. Download **`inkwell-1.3.3.apk`** from the same Releases page.
2. Open the downloaded file. Android will ask to allow installing from this source — allow it, then tap
   **Install**.
3. Open **Inkwell**. On first launch it shows **Connect to Inkwell** — type the address from step 1.5
   above (e.g. `http://192.168.1.20:8787`) and tap **Connect**. The dashboard opens fullscreen.

*Prefer USB?* Plug the device into the PC, run `adb reverse tcp:8787 tcp:8787` on the PC (adb comes with
Android platform-tools), and enter `http://127.0.0.1:8787` in the app.

**Any other device (iPad, laptop, another browser):** open the same `http://<your-pc-ip>:8787` address in
its browser. The Android app is just a fullscreen wrapper around that page.

### 3. Make it yours

Tap the **gear** (top right) → **Settings**:

- **Appearance** — pick one of five themes (Ember, Phosphor, Cyberdeck, Limewire, Mainframe).
- **Companion** — choose your buddy: Inky, Mochi, Bloop, Watt or Pip (remembered per device).
- **Behaviour** — turn companion speech bubbles and companion sounds on or off.
- **Hermes chat PIN** — enter the current PIN and a new 6-digit PIN, then hit **Save**; change it without touching `config.json`.
- **Location** — type your city (`Austin` or `Denver, CO`) and hit **Save**; weather updates right away.

### Removing it

- **Windows:** Settings → Apps → **Inkwell** → Uninstall. This stops the server and removes the app,
  the shortcuts, and the startup entry. (Your `config.json` and calendar `events.json` live in
  `%LOCALAPPDATA%\Inkwell` — uninstall removes them too.)
- **Android:** uninstall the Inkwell app as usual.

## Optional extras

Inkwell works with **nothing else installed**. Two optional extras add more cards; both are detected
automatically if present on the same PC.

| Card / feature | Needs PhoneBox agent? | Needs Hermes Agent? |
|---|---|---|
| Clock, Weather, Calendar, themes | No | No |
| System stats (CPU/RAM/GPU/disks/uptime) | No — built-in local collector | No |
| Music / Now Playing / volume / spectrum | **Yes** | No |
| Fleet / Hermes sessions & cron | Yes | For live data |
| Hermes chat (PIN protected) | No | **Yes** (`hermes` CLI in PATH) |
| Hermes dashboard link (optional) | No | No Hermes needed — needs **Tailscale** on the device if you use a `*.ts.net` link |

- **PhoneBox** — runs a small local agent on `http://127.0.0.1:8765`; Inkwell picks it up automatically
  when it's running. (Override the URL with the `INKWELL_AGENT_URL` environment variable.)
- **Hermes Agent** — if the `hermes` CLI is installed, the Hermes tab gets live chat, sessions and cron.
  On first run Inkwell generates a random 6-digit PIN, prints it once in the console
  (`[inkwell] chat PIN: 123456 (also in config.json)`) and writes it to `config.json` under `chat.pin`.
  Enter it once on the keypad; the browser remembers it on that device. You can change the PIN any time in
  Settings → **Hermes chat PIN** (enter the current PIN, then the new one).
- **Hermes dashboard link (optional, off by default)** — the Hermes tab can show an *Open Hermes dashboard*
  card pointing at `dashboardUrl` in `config.json`. It is **hidden when empty**, which is the default.
  If you set it to a Tailscale address (e.g. `https://my-pc.tail1234.ts.net/`), that link only opens on a
  device that is **signed in to the same Tailscale tailnet** — install the Tailscale app on the tablet and
  sign in, or skip the card. Any address the device can reach works too
  (e.g. `http://192.168.1.20:9119` for a service on your own LAN).

> **Tailscale is not required for Inkwell.** Your PC and tablet talk directly over your Wi-Fi with the
> `http://<pc-ip>:8787` address. Tailscale only comes into play if you want the optional dashboard link
> above, or if you'd like to reach Inkwell itself from outside your home: install Tailscale on both
> devices, sign in to the same tailnet, and use `http://<your-pc-tailscale-ip>:8787`.

Without them, System still shows real local numbers (GPU details via `nvidia-smi` when present), Music
shows quiet empty states, Fleet says "Hermes not detected", and the chat card explains that Hermes Agent
isn't installed.

## Using it

Six tabs along the bottom: **Home · Music · Fleet · Hermes · System · Calendar**.
Swipe left or right anywhere (except controls/sliders/chat input) to move between tabs.

- **Gear button** (top right) opens **Settings**: Appearance, Companion, Behaviour, Hermes chat PIN, Location (see step 3 above).
- **Companions** — your buddy hangs out in the assistant rail: tap for a boop, double-tap for speech
  bubbles, hold to pet, drag to move.
- **Themes** are remembered per device; **chat PIN** is remembered per browser.

### Companions

Five little pixel characters keep you company. All of them have moods, lines and a tiny voice.
Companions keep their own colours in every theme (Inky is the green squid by default).

![The Inkwell companions](docs/screenshots/companion-lineup.png)

- **Inky** — the squid. Squishy, cheerful, slightly obsessed with boops.
- **Mochi** — the ginger cat. Aloof until you pet it, then purrs forever.
- **Bloop** — the slime. Low-key, wobbly, happy to just be here.
- **Watt** — the little robot. Beeps in binary, always on watch.
- **Pip** — the owl. Wide-eyed night shift, hoots at the fleet.

Pick one in **gear → Settings → Companion** — your choice is remembered per device.

![Companion picker in Settings](docs/screenshots/settings-companion.png)

What they do:

- **Tap** = boop (heart + chirp). **Three quick boops** = a little hooray burst with sparkles.
- **Double-tap** = toggle speech bubbles.
- **Long-press (hold ~0.5 s)** = pet them: happy squish, hearts, a purr line, and a pet counter with
  milestones at 5, 10, 25, 50 and 100 pets.
- **Drag** = move them anywhere; they remember where they were.
- **Cursor lean** — with a mouse or pen they lean a few pixels toward the pointer.
- **Mood extras** — music notes float up while a track plays, sparkles when the fleet is busy, zzz when
  idle. Turn **Companion sounds** on or off in Settings → Behaviour.

## Configuration

On first run Inkwell creates `config.json` from `config.default.json` (in the install folder, or next to
`server.py` when running from source), with a fresh random PIN:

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
- `dashboardUrl` — optional link for the Hermes dashboard card (hidden when empty).
- `weather.name/lat/lon` — location used by `/api/weather`; updated by Settings → Location.
- `chat.*` — Hermes chat enable flag, profile, named session, PIN, timeout and max message length. The PIN
  can also be changed from Settings → **Hermes chat PIN**.
- `events.json` — calendar events: `[{"date":"2026-12-25","title":"Dinner","time":"18:00"}]`.

## Troubleshooting

- **Tablet can't connect** — make sure the tablet is on the same Wi-Fi and the PC's firewall allows Python
  (or Inkwell) on private networks. The console prints the exact URL to type.
- **Address changed / wrong IP** — check the address printed at startup; home routers can reassign IPs.
  In the Android app, if the dashboard stops loading the error screen lets you edit the address and retry.
- **Port already in use** — run `python server.py --port 8788` (or change `"port"` in `config.json`).
- **Nothing plays / Music is empty** — that needs the optional PhoneBox agent (see above).
- **Hermes dashboard card is missing or won't open** — the card only appears when `dashboardUrl` is set in
  `config.json` (empty by default). If the address is a `*.ts.net` name, the device needs the **Tailscale**
  app installed and signed in to the same tailnet; otherwise use an address the device can reach directly
  (e.g. `http://192.168.1.20:9119`). Inkwell itself does not need Tailscale — see *Tailscale is not
  required* above.
- **Forgot the PIN — it's in `config.json` under `chat.pin`; if you know it you can change it in Settings →
  Hermes chat PIN**.
- **Themes won't change** — reload the page once (Ctrl+F5); the service worker caches the app shell.
- **Weather unavailable** — Inkwell needs internet access to open-meteo.com.
- **Windows warns about the installer or the APK** — they're unsigned / sideloaded, so Windows
  SmartScreen and Android's "unknown apps" prompt are expected. Choose *More info → Run anyway* on Windows
  and *Allow* on Android.

## Run from source (macOS / Linux / Unix)

```bash
git clone https://github.com/oJingUH/inkwell.git
cd inkwell
python3 server.py --open
```

Open **http://localhost:8787** (or the address printed at startup for other devices on your network).
Only Python 3.9+ is needed — everything is stdlib. Pass `--port 8790` to use another port, `--app` to
prefer an Edge/Chrome app window, or `--pidfile FILE` to record the server PID.

## Development

- Run from source: `python server.py --port 8790` (everything is in `server.py` and `public/`).
- Android app: see [`android/`](android/).
- Windows installer: `python installer/build.py` (uses Inno Setup 6; bundles embeddable Python 3.12.7
  and writes `dist/Inkwell-Setup-1.3.3.exe`).
- The local collector and server are stdlib-only; no pip packages required at runtime.

## Credits / licence

Built for a tablet on a desk. MIT licensed — see [LICENSE](LICENSE). © 2026 Squid.
