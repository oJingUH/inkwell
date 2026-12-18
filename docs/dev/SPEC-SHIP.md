# Inkwell — ship it: standalone mode, first-run, repo prep, Windows installer

Goal: a friend with **nothing installed** downloads one `Inkwell-Setup-<ver>.exe`, runs it, and has a working
dashboard (browser opens on localhost) — no PhoneBox agent, no Hermes, no Python, no config editing. The Android
APK (separate brief, droid) ships alongside. Everything committed to a GitHub repo + release by Episteme.

Bound by: SPEC.md, SPEC-HERMES.md, SPEC-POLISH*.md, SPEC-THEMES.md (behaviour, layout fit, 12px/4.5:1, themes).
Edit: `server.py`, `public/*` (index.html, style.css, app.js), `README.md`, `LICENSE` (new), `.gitignore` (new),
`config.default.json` (new), `installer/*` (new), `docs/*` (new), `run.sh` (new). You may move `SPEC*.md` →
`docs/dev/`. Do NOT touch `public/assets/`, `public/icons/`, `assets_src/` (except reading the icon for installer
build), `designs/`, `android/`. The detached :8787 server is Episteme's — leave it alone; test on `--port 8790+`.

## 1. Standalone mode (no PhoneBox agent)

- Agent base URL: default `http://127.0.0.1:8765`, overridable with env `INKWELL_AGENT_URL` (used for testing
  standalone with `http://127.0.0.1:1`). Keep current behaviour when the agent is reachable.
- When the agent is unreachable the server must still work end-to-end using a **local, stdlib-only collector**
  (background thread, ≤1.5 s sample, never blocks a request; cache last snapshot):
  - Windows (primary): CPU load (ctypes `GetSystemTimes` delta), RAM used/total (ctypes `GlobalMemoryStatusEx`),
    disks (`shutil.disk_usage` per existing drive letter), uptime (ctypes `GetTickCount64`), CPU name (`winreg`
    `ProcessorNameString`), GPU name/load/vram/temp via `nvidia-smi --query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu --format=csv,noheader,nounits`
    if present else `{name:null,…}`; net rates optional (omit/None → UI shows "—").
  - Linux (for the mac/Linux manual-run docs): `/proc/stat`, `/proc/meminfo`, `/proc/uptime`, `shutil.disk_usage`
    on `/`, `os.cpu_count`, `platform.processor`. macOS: best effort, missing fields None.
  - `/api/state` in standalone returns the **same JSON shape the UI already reads from the agent** (read
    `public/app.js` and match every field the UI consumes: `pc.cpu/gpu/ram/disks/net/uptime…`, host/os strings,
    media/audio empty). Check the System page + Home render real numbers in standalone and never show `NaN`,
    `undefined`, or blank cards — `—`/`n/a` for missing fields (e.g. GPU temp, net rate, CPU temp).
  - Media: no agent → Now Playing card shows a quiet empty state ("Nothing playing" + keep layout height), Music
    page shows "No media source connected" with controls visibly disabled and no JS errors; playlist/seek calls
    must not throw. Art/spectrum endpoints keep their 404/empty behaviour.
  - `/api/work` no agent → `{hermes:{online:false, agents:[], sessions:[]}}` (match the existing shape) and the
    UI shows a clean empty state: Home fleet card meta "Hermes not detected", Fleet page "Hermes isn't connected
    on this PC — install PhoneBox or Hermes Agent to see the fleet." (cards/sections still laid out, no blank
    error). `/api/calendar` and `/api/tasks` stay as today (empty).
  - `/api/health` keeps `{ok, agent, host, version}` and adds `mode: "agent"|"standalone"`. `host` = friendly
    machine name (`platform.node()` split at `.`) in standalone.
- **Hermes chat without Hermes**: `/api/chat/status` → when the hermes CLI is not found
  (`shutil.which("hermes")`, `%LOCALAPPDATA%\hermes\bin\hermes.exe`, `%LOCALAPPDATA%\hermes\hermes-agent\.hermes\bin\hermes.exe`
  all missing) return `enabled:false, reason:"hermes-not-found"` (plus the existing fields). UI chat card shows a
  clear disabled state ("Hermes chat needs Hermes Agent installed on this PC") with the input/PIN pad hidden or
  disabled; quick chips hidden; no errors. If hermes IS found, behaviour is unchanged (PIN gate etc.).
  `/api/hermes/sessions` and `/api/hermes/cron` → `ok:true` with empty lists when state.db / jobs.json are absent.

## 2. Weather location setting

- `config.json` gains `"weather": {"name": "Denver, CO", "lat": 39.739, "lon": -104.985, "unit": "F"}` (mirror the
  existing `unit` key on read). `/api/weather` uses these lat/lon (old configs without the block → Denver).
- `POST /api/weather/location {name}` → geocode with open-meteo
  `https://geocoding-api.open-meteo.com/v1/search?name=<q>&count=1&language=en&format=json`; success: persist
  `{name: "City, CC" (region optional), lat, lon}`, clear the weather cache, return `{ok:true, name, lat, lon}`;
  no match → `404 {ok:false,error:"not_found"}`; upstream fail → `502 {ok:false,error:"upstream"}`; body ≤1 KB and
  name ≤120 chars (else 400). Atomic config write (temp file + replace).
- Settings sheet: new section **LOCATION** — a text field prefilled with the current weather name + `Save`
  button; success → inline "Saved — updating weather" + weather refetches; failure → inline error. Styled for all
  five themes; must fit at 800×1280 portrait too. (Settings sheet already exists: gear → `.settings-sheet`.)

## 3. First-run bootstrap + launcher flags + minor server additions

- If `config.json` is missing at startup: create it from `config.default.json` (new committed file — sane
  defaults, `chat.pin: ""`), then generate a **random 6-digit PIN** and write it into `config.json`; log it once
  at startup as `[inkwell] chat PIN: 123456 (also in config.json)`. If `events.json` is missing, create `[]`.
  If config exists but `chat.pin` empty and chat enabled → generate one the same way.
- New flags: `--open` (open the dashboard in the browser once listening) and `--app` (prefer an app window:
  `msedge --app=http://localhost:PORT` if Edge exists, else Chrome `--app=`, else default browser), `--pidfile PATH`
  (write own PID on start, remove on clean exit; used by the installer's stop/uninstall helper). `--port`, `--host`
  as today. Keep startup log lines informative for a first-time user (print "Open on this PC: http://localhost:PORT"
  and "On your tablet/phone (same Wi-Fi): http://<lan-ip>:PORT" + a hint that Windows may ask to allow the firewall).
- **Never** log the PIN anywhere else; never leak agent URLs with credentials (none exist).

## 4. Repo + docs for friends

- New files: `LICENSE` (MIT, "Copyright (c) 2026 Squid"), `.gitignore` (exclude `config.json`, `events.json`,
  `inkwell.pid`, `verify/`, `dist/`, `__pycache__/`, `*.pyc`, `*.log`, `installer/.cache/`, `android/build/`,
  `android/*.apk*`, `android/keystore/`, `andriod/verify/`, `.DS_Store`), `config.default.json`,
  `docs/screenshots/` (6–8 images downscaled to ≤1200 px wide, ≤250 KB each: ember home, phosphor home,
  limewire home, cyberdeck home, mainframe home, fleet, system, settings sheet — build them from files in
  `verify/themes/` with Pillow), `docs/dev/` (move SPEC*.md there), `run.sh` (`python3 server.py "$@"` for
  mac/Linux, chmod +x), `CHANGELOG.md` (v1.2.0 entry describing standalone mode, themes, location setting).
- Rewrite `README.md` for a stranger: hero line + screenshot, What it is (personal tablet dashboard: clock,
  weather, system, media, Hermes fleet + chat, calendar; 5 themes), **Quick start** — Windows: download
  `Inkwell-Setup-x.y.z.exe` from Releases → run → dashboard opens in browser (Windows Firewall prompt: Allow);
  Android tablet/phone: install `inkwell-x.y.apk` from Releases → open → type the address Inkwell shows
  (`http://<pc-ip>:8787`) → Connect (USB alt: `adb reverse tcp:8787 tcp:8787` then `http://127.0.0.1:8787`);
  macOS/Linux/manual: `python3 server.py --open` (stdlib only, Python 3.9+); then Using it (six tabs, gear →
  Settings: themes, location, mascot speech; Hermes chat PIN — printed at startup and in config.json; standalone
  vs PhoneBox-bridged mode + which cards need what), Configuration (config.json keys), Troubleshooting (firewall,
  wrong IP, port in use → `--port`, PIN, themes not changing → reload), Development (run from source, android/
  folder, installer/ build), Credits/licence. Keep it scannable, no internal jargon.
- Bump `VERSION` to `1.2.0` in server.py (and anywhere the UI shows it).

## 5. Windows installer — Inno Setup 6 (per-user, no admin)

- Files: `installer/inkwell.iss`, `installer/build.py` (runs with `%LOCALAPPDATA%\hermes\tools\python-3.14.9+20261021-win32-x64\python.exe`),
  optional `installer/stop-inkwell.cmd` helper.
- `build.py`: ensure Python **embeddable** 3.12.7 (`https://www.python.org/ftp/python/3.12.7/python-3.12.7-embed-amd64.zip`,
  11,062,583 bytes; cache under `installer/.cache/`, verify size) is unpacked to `installer/.cache/py`; stage
  `installer/.cache/layout/` = `server.py`, `public/` (only what the site needs), `config.default.json`,
  `LICENSE`, `README.md`, `python/` (embed) ; make `installer/.cache/inkwell.ico` from `public/icons/icon-512.png`
  (Pillow, multi-size 16..256). Then run ISCC (`C:\Program Files (x86)\Inno Setup 6\ISCC.exe` or wherever Inno
  landed — check both Program Files; it may need `winget install JRSoftware.InnoSetup` first) on the .iss →
  `dist/Inkwell-Setup-<ver>.exe`. Print sizes + sha256.
- `.iss`: AppName `Inkwell`, AppVersion 1.2.0, AppId a stable GUID, `PrivilegesRequired=lowest`,
  `DefaultDirName={localappdata}\Inkwell`, `DisableProgramGroupPage=yes`, `OutputDir=..\dist`,
  `OutputBaseFilename=Inkwell-Setup-1.2.0`, `SetupIconFile=..\.cache\inkwell.ico`, `UninstallDisplayIcon={app}\icon.ico`,
  compressed solid lzma2. Files: layout → `{app}`; plus generated launchers into `{app}`:
  - `inkwell.cmd` → `"%~dp0python\python.exe" "%~dp0server.py" --open --pidfile "%~dp0inkwell.pid"` (shows console so
    the user can read the URLs + PIN; keep window open at exit with `cmd /k`? no — `pause` not needed since
    --open opens browser; leave as is), `inkwell-hidden.vbs` (same argv, window style 0, for autostart),
    `stop-inkwell.cmd` (taskkill /PID from `inkwell.pid` then delete pid file).
  - Tasks: desktopicon (unchecked by default), startup (`{userstartup}\Inkwell.lnk` → `inkwell-hidden.vbs`, checked),
    autostart via [Icons] + [Tasks].
  - [Run]: `{app}\inkwell.cmd` `Flags: nowait postinstall skipifsilent` (opens the dashboard after install).
  - [UninstallRun]: `{app}\stop-inkwell.cmd` before delete.
  - Icons for shortcuts: `{app}\icon.ico`.
- **Do not disturb Squid's own install** (`C:\Users\Rubixcube\repos\inkwell` + its Startup `Inkwell.vbs` +
  running :8787 server). Test the installer silently into a scratch dir and clean up:
  `Inkwell-Setup-1.2.0.exe /VERYSILENT /CURRENTUSER /DIR="C:\Users\Rubixcube\AppData\Local\Temp\inkwell-it" /NOICONS /MERGETASKS=""` →
  run `<scratch>\python\python.exe <scratch>\server.py --port 8791` with `INKWELL_AGENT_URL=http://127.0.0.1:1`
  → curl `/api/health` (mode standalone, agent false), `/api/state` (real cpu/ram/disk numbers, no NaN/null
  gaps that break UI), `/api/work` (hermes offline), `/api/weather`, `/` 200 → then run
  `<scratch>\unins000.exe /VERYSILENT` and confirm the dir is gone. Report what happened.
- Also bump `autostart/`? keep existing repo scripts; mention in docs/dev only.

## 6. Acceptance / report

1. Standalone test (own server, `INKWELL_AGENT_URL=http://127.0.0.1:1`, port 8790): all six pages load in a
   headless browser with zero console errors and no `undefined`/`NaN` visible; home shows real clock/weather/
   system numbers + "Nothing playing" + "Hermes not detected"; Fleet page empty state; Hermes tab chat card
   disabled state (no PIN pad); System page real CPU/RAM/disks values.
2. Agent-mode regression (real :8765 reachable, own port 8791): current behaviour intact — /api/state proxied,
   chat status enabled (hermes found), sessions/cron, themes still switch, settings location new field ok.
3. Weather location: `POST /api/weather/location {"name":"Austin"}` → ok + config.json weather block updated +
   `/api/weather` shows Austin; nonsense name → 404 JSON. Restore Denver in Squid's real `config.json` after
   testing? (Don't touch Squid's live config.json — test on a copy: run with `--config`? no such flag → instead do
   the geocode test on a scratch copy of the repo's config, or restore exact original bytes afterwards. Prefer:
   back up config.json, test, restore.)
4. First-run bootstrap: in a temp copy of the repo without config.json, start server (temp port) → config.json
   created with a 6-digit PIN, events.json created, PIN printed once; second start doesn't regenerate.
5. Installer: builds to `dist/Inkwell-Setup-1.2.0.exe`; silent test-install + run on 8791 + curl checks + silent
   uninstall as in §5; report size + sha256.
6. Repo docs: README/CHANGELOG/LICENSE/.gitignore/config.default.json/docs screenshots/docs/dev exist; `git status`
   preview of what would be tracked (Episteme does the git init/commit — you don't).
7. Screenshots for the standalone UI states → `verify/ship/standalone-home.png`, `standalone-fleet.png`,
   `standalone-hermes.png`, `standalone-music.png`, `settings-location.png`; inspect them yourself.
8. Report last: files changed, numbers, commands, real outputs, unverified list.
