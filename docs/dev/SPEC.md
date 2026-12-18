# Inkwell — tablet dashboard (build contract)

Inkwell is a personal tablet dashboard for Squid, built to feel like PhoneBox but warm, playful and tailored:
big clock/date, Denver weather, now-playing music with controls, the Hermes AI fleet (agents, live sessions,
kanban tasks), Windows system stats, and a calendar. A pixel-squid mascot ("Inky") floats on every page and
reacts to what the machine is doing.

Run on PHYXEON (Windows, `C:\Users\Rubixcube\repos\inkwell`), opened fullscreen in the tablet's browser over
Wi-Fi or the USB cable. An APK wrap comes later; do NOT build an Android app now.

## Hard rules

- Project root: `C:/Users/Rubixcube/repos/inkwell`. Work only inside it. No git commands that change state.
- **Do NOT modify anything under `public/assets/` or `public/icons/`** — the sprite sheet, `inky.json` and
  the icons are supplied (see "Mascot assets"). Integrate them, never regenerate them.
- **Python 3.10+ standard library only.** No pip installs, no third-party packages, no Node, no build step.
- Frontend: plain HTML + CSS + ES modules. No frameworks, no CDNs, no external fonts/images.
  The only outbound network call anywhere is the server → open-meteo weather fetch.
- Never touch PhoneBox's own files/config (`%APPDATA%\PhoneBox`, `%LOCALAPPDATA%\PhoneBox`) — read-only API use.
- Do NOT write to the Obsidian vault; do not run `hermes` CLI.
- Do not change any setting on the tablet or the phone. The ONLY ADB command allowed is
  `adb -s <serial> reverse tcp:8787 tcp:8787` and screen capture/`am start` for your own verification.

## Who owns which file

| File | Owner |
|---|---|
| `server.py` | neon |
| `public/index.html`, `public/style.css`, `public/app.js`, `public/mascot.js` | neon |
| `public/manifest.webmanifest`, `public/sw.js` | neon |
| `public/assets/inky-sheet.png`, `public/assets/inky.json`, `public/icons/*` | PROVIDED — read only |
| `config.json` (optional overrides), `events.json` (local calendar events, `[]`) | neon |
| `run.cmd`, `README.md` | neon |
| `assets_src/*` | PROVIDED — do not touch |

## Data source (already running on this box)

The PhoneBox agent listens on `http://127.0.0.1:8765` (loopback only, no auth). `server.py` proxies to it.
If the agent is unreachable every endpoint must still answer with JSON and the UI must show an honest
"agent offline" state — never crash, never invent numbers.

### Agent endpoints you proxy or read

| Call | Meaning | Shape notes |
|---|---|---|
| `GET /api/state` | live machine snapshot (1 s) | see sample below |
| `GET /api/work` | Hermes fleet | `sessions[]` + `hermes.{online,agents[]}` |
| `GET /api/info` | agent info | has `adb` (full path to adb.exe), `deviceEntries[{serial,name}]`, `connected`, `via` |
| `GET /api/config` | public config | `config.weather = {city:"Denver", lat:39.739, lon:-104.985, unit:"celsius"}` |
| `GET /api/art` | current album art bytes | `image/*`; 404 when nothing playing → proxy as 204 |
| `GET /api/spectrum` | 48 audio bands (0..1) while a panel widget wants it | `{shown,active,fps,b:[...]}` |
| `GET /api/calendar` | agent calendar events | currently `{"events":[],"updated":...,"errors":[]}` |
| `POST /api/media/{action}` | `playpause`, `next`, `prev`, or `seek` with `?ms=<positionMs>` | returns `{ok, media}`; 400 on failure |
| `POST /api/volume?level=0..100` or `?op=mute\|up\|down` | master volume | returns `{volume, muted, canControl}` |

Sample `GET /api/state` (abridged, real values):

```json
{"ts":1797558863660,"host":"PHYXEON","os":"windows",
 "pc":{"cpu":15.8,"cpuTemp":null,"cpuName":"AMD Ryzen 9 5900X 12-Core Processor",
       "ramUsedGb":22.1,"ramTotalGb":31.9,
       "gpu":{"name":"NVIDIA GeForce RTX 3080","util":87,"temp":60.06,"power":101.65,"powerLimit":100,
              "vramUsed":2.3,"vramTotal":10,"fan":0,"vendor":"nvidia"},
       "netDownBps":1978,"netUpBps":700,"uptimeSec":987529,
       "disks":[{"name":"C:","usedGb":722,"totalGb":953,"isSystem":true},{"name":"D:","usedGb":1580,"totalGb":3726}],
       "gpus":[ ...same gpu object... ]},
 "media":{"app":"Spotify","title":"BOBA","artist":"SOFI TUKKER","album":"BOBA","playing":true,
          "posMs":138115,"durMs":174467,"artId":18,"canSeek":true,"players":1},
 "audio":{"volume":0,"muted":false,"canControl":true},
 "ping":{"ms":5,"avgMs":4.8,"lossPct":0}}
```

`media` may be `null`; `gpu` may be missing fields (temp null, fan null); `disks` may be absent; always guard.
`gpu.util` is 0..100. `netDownBps/netUpBps` are bytes/sec. `posMs` is only fresh as of the state frame —
for the Music page compute progress locally from `posMs` + elapsed time while `playing` is true.

Sample `GET /api/work` (abridged):

```json
{"sessions":[{"id":"hermes:local-…","tool":"hermes","name":"rubixcube-28ed3d","project":"Rubixcube",
   "status":"busy","model":"deepseek-v4.1-flash-fast","totalTokens":85727,
   "startedAt":1797549926700,"heartbeat":1797558876681,"recent":true,"title":null,
   "waitingFor":null,"lastTool":null,"outcome":null}],
 "hermes":{"online":true,"titles":true,
   "agents":[{"name":"default","status":"busy","tokens":186820225,"cost":12.4314,"sessions":1316,
              "lastActive":1797558876681,"model":"deepseek-v4.1-flash-fast"},
             {"name":"sejong","status":"offline","tokens":1027554,"cost":0.4847,"sessions":1265,
              "lastActive":1796077397383,"model":"deepseek-flash"}]},
 "github":{"user":null,"notifications":0,"error":"…"}}
```

`session.status` seen: `busy`, `idle`. `agent.status` seen: `busy`, `online`, `offline`. Timestamps are epoch ms.
Ignore `github` (broken on this box).

Kanban tasks (read directly, read-only SQLite):

- DB: `%LOCALAPPDATA%/hermes/kanban.db`, opened with `file:<path>?mode=ro` URI so a live WAL never blocks reads.
- `SELECT id,title,status,assignee,priority,created_at FROM tasks WHERE status NOT IN ('done','archived') ORDER BY created_at DESC LIMIT 30`.
  Active statuses are `todo/ready/running/blocked` (anything not done/archived). `created_at` is epoch ms.
- Missing DB or any sqlite error → `{"tasks":[], "error":"..."}`, HTTP 200.

## server.py contract

`ThreadingHTTPServer`, binds `0.0.0.0`, port from `config.json` → CLI `--port` → default **8787**.
Single-instance: if the port is taken, print a clear message and exit(1).
Startup log (stdout): agent reachability, `http://<lan-ip>:8787` LAN URL, and whether `adb reverse` was set.

Static: `/` → `public/index.html`; `/style.css`, `/app.js`, `/mascot.js`, `/sw.js`, `/manifest.webmanifest`,
`/assets/*`, `/icons/*` from `public/`. Correct content types (`.js` = `text/javascript`, `.webmanifest`,
`.png` image/png, `.json`, `.svg`). `Cache-Control: no-store` on `/` and `*.js|css|html`; long cache on assets.
No path traversal (`resolve()` must stay under `public/`). Every unknown `/api/*` → JSON 404.

Dashboard endpoints (all `GET` unless noted; always HTTP 200 with JSON unless stated):

| Route | Returns |
|---|---|
| `/api/health` | `{"ok":true,"agent":bool,"host":str|null,"version":str}` |
| `/api/state` | agent state passthrough, or `{"ok":false,"error":"agent unreachable"}`. Add `"ageMs"`. Cache ≤0.5 s. |
| `/api/work` | agent `/api/work` passthrough, or `{"ok":false,"sessions":[],"hermes":null,"error":...}` |
| `/api/tasks` | `{"tasks":[{id,title,status,assignee,priority,created_at}],"counts":{"running":n,"ready":n,"blocked":n,"todo":n}}` |
| `/api/weather` | normalized, cached 10 min, see below |
| `/api/calendar` | `{"local":[{"date":"YYYY-MM-DD","title":str,"time":"HH:MM"|null}],"agent":[…passthrough events…]}` |
| `/api/art` | proxy image bytes + upstream content-type; 204 if agent has no art |
| `/api/spectrum` | agent passthrough |
| `/api/media/<action>` (POST) | proxy `POST /api/media/<action>` (forward `?ms=`), return status + body |
| `/api/volume` (POST) | forward `?level=`/`?op=` to agent, return body |
| `/api/config` | `{"unit":"F","mascot":{"enabled":true,"size":160,"speech":true},"port":8787}` merged from `config.json` |

`/api/weather`: read lat/lon from agent `/api/config` (`config.weather`), fall back to Denver `39.739,-104.985`;
city name from the same. Fetch `https://api.open-meteo.com/v1/forecast` with
`current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m,is_day`,
`daily=weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset`,
`hourly=temperature_2m,weather_code,precipitation_probability`,
`timezone=America/Denver&temperature_unit=fahrenheit&wind_speed_unit=mph&forecast_days=5`.
Return:
`{"city":"Denver","unit":"F","now":{"temp":38.8,"feels":…,"humidity":…,"wind":…,"code":0,"isDay":1},
  "days":[{"date":"2026-12-17","max":…,"min":…,"code":…}×5],"hourly":[{"time":"…","temp":…,"code":…,"precip":…}×24],
  "sunrise":"…","sunset":"…","updated":<epoch ms>}`.
Fetch failure (no cache): `{"ok":false,"error":…}` HTTP 200.

Auto `adb reverse` on startup: read `adb` from agent `/api/info`; if the file exists and `deviceEntries` is
non-empty, run with a 8 s timeout `[adb, "-s", serial, "reverse", "tcp:<port>", "tcp:<port>"]` and log the outcome.
Any failure is logged, never fatal. (This lets the tablet open `http://127.0.0.1:8787` over USB.)

Also a `GET /api/state` poller thread: while at least one client asked for `/api/state` in the last 60 s, fetch
`/api/state` every 1 s into a cache the endpoint serves (avoids N clients hammering the agent). Simpler acceptable:
short cache with a lock. Must not die on exceptions.

## Front-end

Single page app, `public/index.html` + `app.js` (ES module) + `style.css`. No router libs: hash-based tabs
(`#home #music #fleet #system #calendar`), default home. Bottom tab bar with 5 inline-SVG icons + labels,
≥52 px tall; active tab = amber pill. Header strip: "INKWELL" wordmark left, right: host chip
(`● PHYXEON` teal when live / `● agent offline` red) + clock is page content, not header.

Design tokens (use these exact values as CSS custom properties on `:root`):

```
--bg #15110f   --bg2 #1b1614   --card #241c19   --card2 #2b211d
--edge rgba(255,226,200,.10)   --ink #f7ece2   --muted #b7a498   --dim #8a7669
--amber #ffb347   --teal #58d6c4   --coral #ff9b7e   --danger #ff6b6b   --ok #7ed957
```
Card radius 22 px, inner padding 18–22 px, `1px solid var(--edge)`, subtle top-lighter gradient
(`linear-gradient(180deg, var(--card2), var(--card))`). Body bg: `--bg` with a very soft warm radial glow
top-left. Font stack `ui-rounded, "Segoe UI Variable Display", "Segoe UI", Roboto, system-ui, sans-serif`;
numbers `font-variant-numeric: tabular-nums`. Headings sentence case, letterspaced small caps labels in `--muted`.
Touch targets ≥ 48 px. `prefers-reduced-motion` respected (disable mascot bob/drag inertia & transitions).
Layout: content max-width 1180 px centered, 16 px gutters, CSS grid `repeat(12,1fr)` with cards spanning
columns; below 900 px width collapse to a single column stack. Works 1280×800 landscape, 1024×600, 800×1280 portrait.

Pages:

1. **Home `#home`**
   - **Clock card** (span ~7): huge time `HH:MM` (~clamp(64px,12vw,140px)), seconds as a small dim suffix when
     `config.showSeconds` (default true) — the clock ticks client-side; date line "Thursday, December 17" and a
     time-of-day greeting ("Good evening, Squid").
   - **Weather card** (span ~5): big current temp (°F), WMO label + inline SVG icon, "Feels like", wind mph, humidity,
     hi/lo today, then a compact 5-day strip (weekday, icon, min/max).
   - **Now playing card** (span ~7): art thumb (48–64 px from `/api/art`), title/artist, previous/play-pause/next
     buttons, thin progress bar (not seekable here — Music page handles seeking). Empty state: "Nothing playing".
   - **System at a glance** (span ~5): three slim bars CPU / GPU / RAM with % values.
   - **Fleet at a glance** (span 12): one row per Hermes agent + count of running sessions; tapping opens `#fleet`.
2. **Music `#music`**
   - Full now-playing card: big album art (square, up to 320 px, rounded 20 px; use `/api/art`, on error draw a
     warm placeholder with a music-note SVG), title, artist, album, big transport row (prev / play-pause / next,
     56 px round buttons), seekable progress bar (pointer drag + tap → `POST /api/media/seek?ms=`), mm:ss / mm:ss.
   - Volume row: mute toggle + slider 0–100 → `POST /api/volume?level=` (debounce 150 ms while dragging, commit on
     release; reflect `audio.volume`/`audio.muted` from state). Slider styled with accent fill.
   - Optional: a slim 24-bar spectrum strip driven by polling `/api/spectrum` every 200 ms while this page is
     visible and music is playing (bars teal→amber). Skip gracefully when `b` is null.
   - When `media` is null: centered empty state "Nothing playing — start something on PHYXEON".
3. **Fleet `#fleet`** — the "AI dashboard" core
   - **Agents**: one card per `work.hermes.agents`: name, status dot (busy=amber pulsing, online=teal, offline=dim),
     model, tokens (compact: `186.8M`), cost (`$12.43`), sessions count, last active relative ("12 min ago").
     Busy ones get an amber left border.
   - **Sessions**: list of `work.sessions`: project or session name (`project` → `name`), model, status chip,
     total tokens compact, "active 3 s ago" from `heartbeat`; busy first. Cap 12 rows with a subtle "+N more".
   - **Tasks**: from `/api/tasks`: title, assignee chip, status pill (running=amber, ready/todo=teal outline,
     blocked=red), created relative. Group running → ready → todo → blocked. Empty state "Board is clear".
   - Offline state if `work.ok === false` or `hermes === null`: single muted line "Hermes fleet unreachable".
4. **System `#system`**
   - CPU card: big % + horizontal bar + `cpuName` + temp if present.
   - GPU card: util %, temp °C, power W / limit W, VRAM used/total GB, fan if non-null, GPU name.
   - RAM card: used/total GB + bar.
   - Disks card: one bar per disk (C:, D:) with used/total GB and %.
   - Network card: down/up rates humanized (KB/s, MB/s) + ping ms from state.
   - Uptime card: `Nd Nh Nm`.
   - **History chart**: one `<canvas>` sparkline with CPU, GPU and RAM lines over the last 60 s, sampled each
     state poll while this page is visible (client ring buffer; redraw on resize). Legend with colored dots.
5. **Calendar `#calendar`**
   - Month grid, Monday-first, prev/next month buttons, today circled in amber, other-month days dim.
   - Events from `/api/calendar`: `local` events placed on their `date` (dot + title in the cell if it fits);
     `agent` events ignored unless they carry `date`+`title`.
   - Upcoming list (next 5 local events ≥ today, sorted) beside/below the grid; empty → "No events yet. Add some
     in events.json." (small dim line).
   - `events.json` in repo root: `[{"date":"2026-12-25","title":"…","time":"18:00"|null}]`. Seed with `[]`.

Polling (per page, stop when not visible, pause on `document.hidden`, fire immediately on return):
state `/api/state` 1500 ms (Home, System, Music); work 4000 ms + tasks 8000 ms (Fleet; Home needs work at 8000 ms
for the glance row); weather 5 min + calendar 60 s; art: refetch when `media.artId` changes (cache-bust query).
Every fetch: `AbortController` timeout 4 s, catch and keep last good data, flip the host chip to offline after
2 consecutive failures. Never `innerHTML` with text from the API — build nodes with `textContent`.

PWA: `manifest.webmanifest` (name "Inkwell", short_name "Inkwell", `display:"fullscreen"`, `orientation:"any"`,
`background_color`/`theme_color` `#15110f`, `start_url:"/"`, icons `icons/icon-192.png` + `icons/icon-512.png`
any+maskable). `<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">`,
`apple-mobile-web-app-capable`, `theme-color`. `sw.js`: cache the app shell (/, style.css, app.js, mascot.js,
manifest, assets/*, icons/*) with stale-while-revalidate; `/api/*` always network, never cached. Register in
app.js. The page must still work with the SW disabled.

## Mascot — Inky (assets provided)

Files: `public/assets/inky-sheet.png` (256×96 = 8 cols × 3 rows of 32×32 frames, row-major),
`public/assets/inky.json`:

```json
{"image":"assets/inky-sheet.png","cell":32,"cols":8,"nativeScale":5,
 "animations":{"idle":{"frames":[0,1,2,3],"fps":4,"loop":true},
               "blink":{"frames":[4,5,4],"fps":14,"loop":false},
               "groove":{"frames":[6,7,8,9],"fps":7,"loop":true},
               "hot":{"frames":[10,11],"fps":3,"loop":true},
               "wow":{"frames":[12,13,14,15],"fps":7,"loop":true},
               "sleep":{"frames":[16,17,18,19],"fps":2,"loop":true},
               "boop":{"frames":[20,21,20],"fps":12,"loop":false}}}
```

`public/mascot.js` exports `window.Inky = { mount(container, opts) }`. Render into a `<canvas>` of 32×32
internal pixels sized `size` CSS px (default 160; `image-rendering: pixelated`), `ctx.imageSmoothingEnabled=false`,
draw with integer scaling. `opts = {size, speech:true, onSpeechToggle}`. The module owns ALL mascot DOM
(its own wrapper `position:fixed; right:16px; bottom: calc(nav height + 14px); z-index:40;` inside `container`;
pointer-events only on the sprite). Return `{setMood(mood), boop(), say(text), setSpeech(on), destroy()}`.

Moods and priority (app.js computes and calls `setMood`; mascot switches on change):
`boop` (one-shot, 320 ms, returns to previous mood) > `sleep` > `groove` > `hot` > `wow` > `idle`.
- `groove` — `media && media.playing`
- `hot` — `gpu.temp >= 80 || pc.cpu >= 90` (only when not in groove)
- `wow` — any `hermes.agents[i].status === "busy"` (when not groove/hot)
- `sleep` — no pointer/touch/key interaction on the page for 180 s AND not in groove
- else `idle`
- While in `idle`, `groove` or `wow`, schedule a random `blink` (one-shot) every 2.5–6 s.
- `prefers-reduced-motion: reduce` → draw frame 0 of the mood, no blink/bob cycling (still react to boop).

Interaction: tap/click = `boop()` (plays boop frames + a small `♥` DOM float, 600 ms) ; drag (pointerdown+move
>6 px) moves the mascot; position persists in `localStorage["inkwell.mascot.pos"]` as `{right,bottom}` px and is
clamped into the viewport. Double-tap toggles speech bubbles (persist `inkwell.mascot.speech`, default true) and
calls `onSpeechToggle`.

Speech bubble: DOM element above/left of the sprite, max-width 230 px, `--ink` text on `--card2`, 1 px `--edge`
border, radius 14 px, small tail, fades in/out. Show for 4.5 s. Trigger: on mood change (not idle→blink), or a
random idle remark every 2–5 min, never more than once per 60 s; suppress while sleeping. Lines (pick at random,
never repeat the previous one):
- greeting by hour (hour<5 "Still up?", 5–11 "Morning, Squid.", 12–17 "Afternoon, Squid.", ≥18 "Evening, Squid.") — once per page load.
- idle: "Boop me.", "Inky on watch.", "All quiet on PHYXEON.", "Tap me, I squish.", "Doing squid things.", "Dashboard's warm."
- groove: "Good track.", "Tentacles approved.", "Bop mode: on.", "This beat slaps."
- hot: "It's toasty in here.", "GPU's cookin'!", "Sweating over here.", "PC's running hot — mind the temps."
- wow: "A fleet agent is working!", "Busy busy. On it.", "Fleet's moving!", "Something's cooking on the board."
- sleep: "Zzz…", "Five more minutes…", "Napping. Wake me if it breaks."
- boop: "Squish!", "Boop!", "Hehe.", "Oof — gentle!", "♥"

`zzz` overlay: while sleeping, three small DOM `z` characters rise and fade above the sprite (CSS animation).

Mascot must not block page content when dragged: its wrapper is `pointer-events:none`, only the canvas + bubble
have `pointer-events:auto`.

## Files to deliver

- `server.py` — as specified, runnable as `python server.py [--port N]` from the repo root.
- `public/index.html`, `public/style.css`, `public/app.js`, `public/mascot.js`, `public/manifest.webmanifest`, `public/sw.js`.
- `events.json` (`[]`), `config.json` (`{"port":8787,"unit":"F","mascot":{"enabled":true,"size":160,"speech":true}}`).
- `run.cmd` — `@echo off` + `cd /d "%~dp0"` + `python server.py %*` (keeps console visible: it shows the URL).
- `README.md` — what Inkwell is, one-paragraph; how to run (`run.cmd` or `python server.py`); how to open on the
  tablet: Wi-Fi `http://<PHYXEON-ip>:8787` (allow Python through the firewall once) or over USB with
  `adb reverse tcp:8787 tcp:8787` then `http://127.0.0.1:8787`; "Add to Home screen" gives fullscreen; config
  keys; events.json schema; troubleshooting (agent offline, weather failing, port busy); mascot moods table.

## Acceptance checklist (verify yourself before completing)

1. `python server.py` from the repo root starts clean (no traceback) and prints the LAN URL + agent status.
2. `curl -s localhost:8787/api/health` → `"ok":true,"agent":true`.
3. `/api/state` → `host:"PHYXEON"`, numeric `pc.cpu`, `media` object or null. `/api/work` → `hermes.agents` non-empty.
   `/api/tasks` → `tasks` array (no 500 even when empty). `/api/weather` → `now.temp` number, 5 `days`, city Denver.
   `/api/calendar` → JSON with `local` + `agent`. `/api/art` → 200/204. `/assets/inky-sheet.png` → 200 image/png.
   `POST /api/media/playpause` → agent answered (toggle twice to leave playback as you found it).
   `POST /api/volume?level=` → returns volume.
4. In a real browser (headless is fine): page loads with **zero console errors**, all five tabs switch, clock
   ticks, weather numbers render, mascot canvas has non-transparent pixels, no horizontal overflow at 1280×800,
   1024×600 and 800×1280. Check at least one real interaction per page (tab switch, play/pause button fires a POST,
   calendar next-month button, volume slider sets a value).
5. Reports: list the files created, the commands you ran, and the actual curl/console results. Report honestly
   anything unverified.
