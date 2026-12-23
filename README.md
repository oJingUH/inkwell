# Inkwell

**A calm, always-on personal dashboard for your tablet or desk — clock, weather, music, system stats, Hermes fleet + chat, calendar and a pet companion in one dark, good-looking screen.**

![Inkwell home screen](docs/screenshots/ember-home.png)

## What it is

Inkwell is a tiny self-hosted dashboard that runs on your PC and opens in any browser on your tablet,
phone, or desktop. It shows:

- **Home** — big clock and date, local weather with a 5-day strip that swipes to a Moon page (phase, illumination, next full/new, next nights), now playing, system at a glance,
  and the Hermes fleet summary.
- **Music** — large album art, transport controls, seek bar, volume and an ambient spectrum that animates
  whenever a track plays (an ambient visual — the bars are a gentle animation, not a live audio analyser).
- **Fleet** — Hermes agents, live sessions and tasks. The Tasks card reads your live kanban boards and
  has a board picker so you can follow whichever board you want (the choice is remembered in the browser).
- **Hermes** — chat with Hermes Agent (PIN protected), recent sessions, cron jobs and a dashboard link.
- **System** — CPU, GPU, RAM, disks, network, uptime and a 60-second history chart.
- **Calendar** — month view plus upcoming events from `events.json` and (optionally) Google Calendar, with US federal holidays built in (observed-date markers and a holiday row in *Upcoming*), an Inbox card (newest 15 emails) and companion announcements.
- **Pet** — the companion's home base: a big animated preview of your chosen buddy, its name (rename right there), mood / energy / happiness, milestones and accessories, one-tap **Pet**, **Play**, **Treat**, **Nap**, **Wake** and **Focus** actions, a plain-language "What Inky can do" card with tappable examples (ask, timers, focus, briefing, barks), stats and history (timers, pets, plays, treats, focus today + streak, days together) and Customise (character picker, rename, sound + barks toggles — all synced with Settings).

It comes with **ten themes** — five green skins (Phosphor, Cyberdeck, LimeWire, Mainframe, Moss),
Ember, plus the four newer ones (Sakura, Abyssal, Drafting Paper — the light one — and Sunset Drive) — and **five pixel companions** — Inky, Mochi,
Bloop, Watt and Pip — one of whom lives on every page (pick your favourite in Settings).

Your companion is also a tiny **pet assistant**: ask it about the weather, time, next event, mail or a
plain summary, set **timers and reminders** (they show as live chips in the rail and chime when they
fire), or ask Hermes anything. Tap the **mic** in the Ask bar to talk instead of typing — it works
in Chrome/Edge on this PC (Web Speech API) and in the Android app (native speech bridge, asks for the
microphone permission the first time); on a plain `http://<ip>` page until the APK is upgraded the mic
just stays hidden and typing works as before. **Smart barks** let it occasionally remark on rain
coming, high RAM/disk, sunrise/sunset, full moons and finished fleet agents (toggle in Settings).
The first time you open it each day it gives a short **daily briefing** (weather, next event, unread
mail, running timers — also shown on your first ask or pet tap). Start a **focus session** with
`focus` / `focus 25` / `focus 45` — your companion naps (zzz) while a countdown chip runs; when it
ends you get a chime and "Focus done — stretch. 💪", and the rail keeps a chip of today's sessions and
your day streak (`focus cancel` stops one). Your companion also has **moods** (happy, neutral, sleepy,
excited) that follow petting, play, treats, time of day and recent activity — the little `mood:` line
in the rail shows the current one, and its idle remarks match. The companion also has tiny
**energy** and **happiness** stats (`⚡` / `♥` in the rail): it loses a little energy while awake and
recovers while napping (sleep, focus sessions or while the dashboard is closed), happiness rises with
petting, play and treats and drifts down slowly when unused. Come back after two or more days and it
greets you with a small welcome-back bubble. Pet it often: at 5 / 10 / 25 / 50 / 100 pets it throws a
little hooray, and pet-milestone accessories (scarf, hat, party hat, crown) appear on the sprite when
the accessory art is installed. Rename your companion in **Settings → Pet**, or head to the **Pet** tab to see everything it can do, check its stats and history, and use the action buttons (pet, play, treat, nap, wake, focus).

There is **no account, no cloud, no build step**. The server is plain Python standard library.

## Install

**You need:** a Windows 10/11 PC and (optionally) an Android phone or tablet on the same Wi-Fi. That's it —
the installer includes its own Python. No Windows PC? See [Run from source](#run-from-source-macos--linux--unix).

Everything you download is on the
**[Releases page](https://github.com/oJingUH/inkwell/releases/latest)**.

### 1. On your PC (Windows 10/11)

1. Download **`Inkwell-Setup-1.16.1.exe`** and run it.
   If Windows shows *"Windows protected your PC"*, click **More info → Run anyway** (the installer is not
   code-signed, so SmartScreen warns about every unknown app).
2. Click through the installer. It installs only for your user (no admin prompt) and keeps
   **"Start Inkwell with Windows"** ticked by default.
3. When it finishes, Inkwell starts and your browser opens the dashboard at **http://localhost:8787**.
   If the browser doesn't open, use **Start Menu → Inkwell**.
4. If **Windows Firewall** asks, click **Allow** (private networks) so your tablet can reach the PC.
5. A black Inkwell console window shows the address for your tablet — and, on first run, your chat PIN:

   ```
   [inkwell] Inkwell v1.16.1 listening on 0.0.0.0:8787 (mode: local)
   [inkwell] Open on this PC: http://localhost:8787
   [inkwell] On your tablet/phone (same Wi-Fi): http://192.168.1.20:8787
   [inkwell] chat PIN: 123456 (also in config.json)
   ```

   Leave that window open (you can minimise it). Closing it stops Inkwell until you open it again from
   the Start Menu.

### 2. On your tablet or phone

**Android app (recommended):**

1. Download **`inkwell-1.16.1.apk`** from the same Releases page.
2. Open the downloaded file. Android will ask to allow installing from this source — allow it, then tap
   **Install**.
3. Open **Inkwell**. On first launch it shows **Connect to Inkwell** — type the address from step 1.5
   above (e.g. `http://192.168.1.20:8787`) and tap **Connect**. The dashboard opens fullscreen. If you
   follow an external link inside the app (e.g. the Hermes dashboard), a floating **← Inkwell** pill
   appears in the corner to bring you back.

*Prefer USB?* Plug the device into the PC, run `adb reverse tcp:8787 tcp:8787` on the PC (adb comes with
Android platform-tools), and enter `http://127.0.0.1:8787` in the app.

**Text size on Android:** the app follows your device's system font size — **Android Settings →
Accessibility → Font size** (or **Display → Font size**), then reopen Inkwell. There is no separate
text-size control inside Inkwell. The dashboard is laid out to take the system scale: at the common
130% (the tablet's setting) and at 200% the cards wrap and grow rather than clip (card headers, the
rail header, the clock card, the weather stats, the system glance rows and the tab bar). In a
browser on any device, use the browser's own zoom.

**Any other device (iPad, laptop, another browser):** open the same `http://<your-pc-ip>:8787` address in
its browser. The Android app is just a fullscreen wrapper around that page.

### 3. Make it yours

Tap the **gear** (top right) → **Settings**:

- **Appearance** — pick one of ten themes (see [Themes](#themes) below).
- **Pet** — choose your buddy: Inky, Mochi, Bloop, Watt or Pip (remembered per device).
- **Behaviour** — turn pet speech bubbles, smart barks and pet sounds on or off.
- **Hermes chat PIN** — enter the current PIN and a new 6-digit PIN, then press **Save**; change it without touching `config.json`.
- **Location** — type your city (`Austin` or `Denver, CO`) and press **Save**; weather updates right away.
- **Google (Calendar + Gmail)** — optional read-only Google connection: paste your own OAuth client ID + secret, press **Save**, then **Connect Google**; toggle event/mail announcements, lead minutes and quiet hours there too (see below).

### Removing it

- **Windows:** Settings → Apps → **Inkwell** → Uninstall. This stops the server and removes the app,
  the shortcuts, and the startup entry. (Your `config.json` and calendar `events.json` live in
  `%LOCALAPPDATA%\Inkwell` — uninstall removes them too.)
- **Android:** uninstall the Inkwell app as usual.

## Optional extras

Inkwell works with **nothing else installed** — PC stats, media and volume are collected by Inkwell
itself on the same PC, so there is no companion agent to install. The only optional extra is
**Hermes Agent**.

| Card / feature | Needs Hermes Agent? |
|---|---|
| Clock, Weather, Calendar, themes | No |
| System stats (CPU/RAM/GPU/disks/network/uptime) | No — collected by Inkwell itself |
| Music / Now Playing / volume / spectrum | No — reads the Windows media session on the same PC |
| Fleet / Hermes sessions & cron | For live data |
| Hermes chat (PIN protected) | **Yes** (`hermes` CLI in PATH) |
| Hermes dashboard link (optional) | No Hermes needed — needs **Tailscale** on the device if you use a `*.ts.net` link |

- **Hermes Agent** — if the `hermes` CLI is installed, the Hermes tab gets live chat, sessions and cron,
  and the Fleet tab shows live sessions and tasks.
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

Without Hermes, the Home fleet card says "Hermes not detected" and the chat card explains that Hermes
Agent isn't installed. Music shows a quiet empty state when no player is running.

## Google Calendar & Gmail (optional)

Inkwell can show your **Google Calendar** alongside `events.json`, show an **Inbox** card on the
Calendar page, and have your companion announce *"something is coming up"* or *"a new email came in"*.
It is completely optional — nothing breaks if you skip it.

- **Read-only, always.** Inkwell only asks for `openid email`, `calendar.readonly` and `gmail.readonly`.
  It never edits, deletes, sends or marks anything read.
- **You bring your own OAuth client.** Create a **Desktop app** OAuth client in the
  [Google Cloud Console](https://console.cloud.google.com/): enable *Google Calendar API* and *Gmail API*,
  configure the OAuth consent screen (add your own Google account as a test user while the app is in
  testing mode), then *Credentials → Create credentials → OAuth client ID → Desktop app*. Copy the Client
  ID and Client secret into **gear → Settings → Google (Calendar + Gmail)** and press **Save**.
- **Connect** opens Google sign-in in the browser **on the PC running Inkwell** (the loopback callback
  lands on `http://127.0.0.1:8787/api/google/callback`). Finish the consent screen, return to the tablet
  and the status line flips to *Connected as you@gmail.com*. **Reconnect Google** repeats the flow if a token is
  revoked (the Settings status line says "Reconnect Google — the sign-in expired").
- **Where tokens live.** Client ID/secret and the resulting refresh/access tokens are stored only in
  `config.json` on the PC (`google` section). They are never returned by `/api/*`, never logged and never
  rendered in the page — except the last 14 characters of the Client ID, which Settings shows in the field
  placeholder (`saved — …sercontent.com`) so you can tell which client is saved. Runtime dedupe state lives in the git-ignored `google-state.json`.
- **Disconnect** clears the refresh/access tokens and the announcement baseline from `config.json` and
  `google-state.json` (your Client ID/secret are kept so you can reconnect without retyping them).
- **What appears where.** A status chip at the top of the Calendar card shows whether Google Calendar is
  connected (`Google Calendar · you@gmail.com · 2 events`); tap it to open Settings. Google events are
  merged into the Calendar month grid and the *Upcoming* list (local events still work exactly as
  before); the *Inbox* card shows the unread-count pill and the newest 15 inbox messages (newest first,
  unread marked with a dot and bold sender; read mail is shown dimmer). A
  background poller (calendar every 5 min, mail every 2 min by default) keeps them fresh and evaluates
  announcements.
- **Announcements + quiet hours.** Events with a timed start are announced once per event `leadMin`
  minutes before they start (default 15; 0 = "starts now"); all-day Google events say *"… is today"*
  during the 08:00–09:59 window. New unread mail (after the baseline at connect time) is announced once
  per message, newest first. Quiet hours (default 23 → 7, local time) suppress both; old mail older than
  12 h is quietly marked as seen instead of announced late. Turn announcements off per kind or change
  lead/quiet hours in the same Settings section. Announcements are spoken by your companion through
  the speech bubble in any tab (and respect the companion speech toggle).

## Calendar & US holidays

![Calendar with US holidays](docs/screenshots/ember-calendar.png)

The Calendar tab always shows the **11 US federal holidays** (New Year's Day, Martin Luther King Jr. Day,
Washington's Birthday, Memorial Day, Juneteenth, Independence Day, Labor Day, Columbus Day, Veterans Day,
Thanksgiving Day, Christmas Day) — no configuration, no account and no internet needed. They are computed
by the server with the standard library and returned by `/api/calendar` alongside your events.

- **Observed dates.** Federal rule: a holiday falling on Saturday is observed the Friday before, one
  falling on Sunday is observed the Monday after (e.g. Independence Day 2026 falls on Sat Jul 4 and is
  observed Fri Jul 3; Christmas 2027 falls on Sat Dec 25 and is observed Fri Dec 24). The month grid marks
  the **observed** day with a teal `★` badge and an outlined short-name pill (centred, outline style — a
  different shape from the filled event pills, so it works in every theme including the light Drafting
  Paper theme); hover the cell for the full name and "(observed)". Grid markers work with Google
  disconnected or `events.json` empty.
- **Upcoming.** Holiday rows are interleaved with your events in date order, styled with a teal left rule
  and a `HOLIDAY` tag, showing the full holiday name and — only when the date was shifted — an
  `Observed Fri, Jul 3 — falls on Sat, Jul 4` note. They are computed, never stored: there is no edit or
  delete control, and nothing is written to `events.json`.
- **Companion.** When the next holiday is within 14 days, the pet's "next up" line and the daily briefing
  mention it (e.g. `Next up: Independence Day (observed) — in 5 d.` / `— today.`); further-away holidays
  still appear in *Upcoming* but don't take over the line.
- **Navigation.** Months that carry no holiday (e.g. April or August) look exactly as before. Moving the
  month view into another year fetches that year's window automatically (`/api/calendar?year=YYYY`), so
  markers near New Year — like Fri Dec 31 2027 for New Year's Day 2028 — show up on both sides of the
  month boundary.
- **Scrollable panels.** Long lists scroll inside their card — Inbox (15 newest emails), Upcoming,
  Tasks (up to 30), Fleet sessions, Hermes sessions/cron, Disks, and the Pet chip strips — with a thin
  theme scrollbar and a fade cue on any edge that hides more content; the page itself doesn't scroll.

## Using it

Seven tabs along the bottom: **Home · Music · Fleet · Hermes · System · Calendar · Pet**.
Swipe left or right anywhere (except controls/sliders/chat input) to move between tabs.

- **Gear button** (top right) opens **Settings**: Appearance, Pet, Behaviour, Hermes chat PIN, Location, Google (Calendar + Gmail) (see step 3 above).
- **Companions** — your buddy hangs out in the assistant rail: tap for a boop, double-tap for speech
  bubbles, hold to pet, drag to move.
- **Voice input** — the Ask bar (speech-bubble button in the habitat corner) has a mic button
  between the text box and send: tap once to listen, tap again to finish. The live transcript shows in
  the input placeholder and the final text is submitted exactly like typed text. Esc (or closing the
  bar) cancels a recording. The mic needs a secure context (`http://localhost:8787` or the Android app);
  in the app the first tap asks for the microphone permission. If voice isn't available the mic is
  simply hidden and typing is unaffected.
- **Themes** are remembered per device; **chat PIN** is remembered per browser.

### Themes

Ten skins in **gear → Settings → Appearance** (two rows of five live mini-previews, the top row all
green — Phosphor, Cyberdeck, LimeWire, Mainframe, Moss; the second row Ember, Sakura, Abyssal,
Drafting Paper and Sunset Drive; the chosen theme
paints before the first frame, so there is no flash on reload). All of them share one refined chrome:
a tighter type scale (tracked uppercase micro-labels, one card radius for inner surfaces, a 1px sheen
on every card), a top-edge indicator over the active tab, consistent focus rings, and shared bar/legend
thresholds — the layout geometry is identical in every theme.

| Theme | Vibe |
|---|---|
| **Phosphor** | CRT terminal — green-on-black with scanlines and block bars |
| **Cyberdeck** | Angular HUD — chamfered corners, grid, slanted nav |
| **LimeWire** | Bold modern lime — rounded pills, heavy numerals, mono labels |
| **Mainframe** | BBS / ANSI — double rules, block shadows, `[F1]`-style tab labels |
| **Moss** | Forest canopy · matte green — misty forest at dawn: deep matte greens, sage leaf accent, sunlit amber, soft leaf-dapple light |
| **Ember** | Warm · default — dark brown/amber, the original Inkwell |
| **Sakura** | Hanami — dusk plum, blossom pink, warm cream, faint petal speckle |
| **Abyssal** | Deep Sea — midnight navy, bioluminescent cyan, coral, sonar rings |
| **Drafting Paper** | The light theme — ivory graph paper, navy ink, blueprint-blue title-block edges, mono labels |
| **Sunset Drive** | Outrun — deep violet with magenta→amber gradient bars and a striped sun behind your companion |

Every theme passes the same contrast bar (body ink ≥ 4.5:1, meta ≥ 3:1); Drafting Paper's body ink
measures 13.45:1 on its cards.

### Companions

Five little pixel characters keep you company. All of them have moods, lines and a tiny voice.
Companions keep their own colours in every theme (Inky is the green squid by default).

![The Inkwell companions](docs/screenshots/companion-lineup.png)

- **Inky** — the squid. Squishy, cheerful, slightly obsessed with boops.
- **Mochi** — the ginger cat. Aloof until you pet it, then purrs forever.
- **Bloop** — the slime. Low-key, wobbly, happy to just be here.
- **Watt** — the little robot. Beeps in binary, always on watch.
- **Pip** — the owl. Wide-eyed night shift, hoots at the fleet.

Pick one in **gear → Settings → Pet** (or the **Pet** tab's Customise card) — your choice is remembered per device. You can also give
your companion a **name** there (saved in `inkwell.mascot.name`, default is the character's own name);
greetings and bubbles use it. The **Pet** tab mirrors the picker, rename and the sound + barks toggles on one card, so both pages always stay in sync.

Each companion also has its **own habitat** behind the assistant rail — Aquarium for Inky, Windowsill for Mochi, Mossy Grove for Bloop, Charging Nook for Watt and Moonlit Branch for Pip — with day/dusk/night lighting and a small weather chip. Use the **toy** and **treat** buttons in the habitat corner to play fetch or hand out a snack, and companions occasionally wander to another spot on the rail (and take short naps).

![Companion picker in Settings](docs/screenshots/settings-companion.png)

What they do:

- **Tap** = boop (heart + chirp). **Three quick boops** = a little hooray burst with sparkles.
- **Double-tap** = toggle speech bubbles.
- **Long-press (hold ~0.5 s)** = pet them: happy squish, hearts, a purr line, and a pet counter with
  milestones at 5, 10, 25, 50 and 100 pets.
- **Drag** = move them anywhere; they remember where they were.
- **Cursor lean** — with a mouse or pen they lean a few pixels toward the pointer.
- **Mood extras** — music notes float up while a track plays, sparkles when the fleet is busy, zzz when
  idle. Turn **Pet sounds** on or off in Settings → Behaviour.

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
  },
  "google": {
    "clientId": "",
    "clientSecret": "",
    "refreshToken": "",
    "accessToken": "",
    "tokenExpires": 0,
    "account": "",
    "calendarId": "primary",
    "notify": { "events": true, "mail": true, "leadMin": 15, "quietStart": 23, "quietEnd": 7 },
    "pollCalendarSec": 300,
    "pollMailSec": 120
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
- `google.*` — optional Google Calendar + Gmail connection: OAuth client id/secret, refresh/access tokens
  (written by the Connect flow — never returned by the API), account address, calendar id, announcement
  settings (`notify.events`, `notify.mail`, `notify.leadMin`, `notify.quietStart`, `notify.quietEnd`) and
  poll intervals. Usually managed from Settings → **Google (Calendar + Gmail)**.
- `google-state.json` (created at runtime, git-ignored) — announcement dedupe keys, unread-mail baseline
  and already-announced mail ids; cleared by **Disconnect**.
- `events.json` — calendar events: `[{"date":"2026-12-25","title":"Dinner","time":"18:00"}]`.

## Troubleshooting

- **Tablet can't connect** — make sure the tablet is on the same Wi-Fi and the PC's firewall allows Python
  (or Inkwell) on private networks. The console prints the exact URL to type.
- **Address changed / wrong IP** — check the address printed at startup; home routers can reassign IPs.
  In the Android app, if the dashboard stops loading the error screen lets you edit the address and retry.
- **Port already in use** — run `python server.py --port 8788` (or change `"port"` in `config.json`).
- **Nothing plays / Music is empty** — start something in a player that publishes a Windows media session
  (Spotify, a browser, Windows Media Player, etc.); Inkwell reads the active session from Windows.
- **Hermes dashboard card is missing or won't open** — the card only appears when `dashboardUrl` is set in
  `config.json` (empty by default). If the address is a `*.ts.net` name, the device needs the **Tailscale**
  app installed and signed in to the same tailnet; otherwise use an address the device can reach directly
  (e.g. `http://192.168.1.20:9119`). Inkwell itself does not need Tailscale — see *Tailscale is not
  required* above.
- **Forgot the PIN?** Open config.json on the PC and read chat.pin, then change it in Settings → Hermes
  chat PIN.
- **Themes won't change** — reload the page once (Ctrl+F5); the service worker caches the app shell.
- **Weather unavailable** — Inkwell needs internet access to open-meteo.com.
- **Google shows “Not connected” / won't connect** — check the Client ID + secret are from a **Desktop app**
  OAuth client with Calendar API and Gmail API enabled, and that the consent screen lists your Google
  account as a test user (while in testing mode). Connect opens the browser on the PC running Inkwell, so
  run it there. If the status line says "Reconnect Google — the sign-in expired", press **Reconnect Google**.
- **No announcements** — check Settings → Google (Calendar + Gmail) toggles, the lead minutes and quiet
  hours (default 23 → 7), and that **Pet speech bubbles** is on under Behaviour. Existing unread mail
  present at connect time is intentionally not announced; only mail that arrives afterwards is.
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
  and writes `dist/Inkwell-Setup-1.16.1.exe`).
- The local collector and server are stdlib-only; no pip packages required at runtime.

## Credits / licence

Built for a tablet on a desk. MIT licensed — see [LICENSE](LICENSE). © 2026 Squid.
