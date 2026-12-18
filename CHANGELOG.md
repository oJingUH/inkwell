# Changelog

## v1.3.3 — 2026-12-18

Swipe between tabs — and the Music visualizer never goes blank again.

- **Swipe navigation** — touch swipe left/right moves through Home → Music → Fleet → Hermes → System →
  Calendar (clamped at both ends). Mouse/pen drags never switch tabs; gestures starting on controls,
  sliders, the mascot, the tab bar, sheets, inputs, the chat column or horizontal scrollers are ignored.
  A swipe does not fire a click/boop/seek on whatever was underneath.
- **Visualizer fallback** — the Music spectrum now survives the PhoneBox agent returning 48 zeros,
  `b: null`, short arrays, HTTP errors or no response: it enters a subtle animated ambient *pulse* mode
  (`.spectrum.pulse`) instead of going blank, with live-band smoothing when real bands arrive.
  `prefers-reduced-motion` paints one static frame. Bars have a visible minimum height.
- **`/api/spectrum` hardening** — non-dict agent answers are replaced with the safe fallback object.
- **Stale sprite cache fix** — `/assets/*` and `/icons/*` (and the manifest) are served with
  `Cache-Control: no-cache` instead of `max-age=86400`, so updated sprites show right after an update.
- **Shell cache v14** — service worker cache bumped for the new client code.
- **Windows installer** — rebuilt as `dist/Inkwell-Setup-1.3.3.exe`; Android build `inkwell-1.3.3.apk`.

## v1.3.2 — 2026-12-18

Companions keep their own colours in every theme — and Inky is now green by default.

- **No theme tinting** — the live mascot and the Settings preview tiles always draw the source sprite
  colours in all five themes (Ember, Phosphor, Cyberdeck, Limewire, Mainframe); the duotone tinting is
  removed. (Supersedes the v1.3.0 “live theme-tinted previews” line.)
- **Green Inky** — Inky's sprite sheet, app icons and preview art are regenerated in neon green
  (`#7ED957` family) instead of coral.
- **Shell cache v13** — service worker cache bumped for the updated mascot script and green sprite art.
- **Windows installer** — rebuilt as `dist/Inkwell-Setup-1.3.2.exe`; Android build `inkwell-1.3.2.apk`;
  docs and screenshots refreshed.

## v1.3.1 — 2026-12-18

Change the Hermes chat PIN from Settings — no more editing `config.json`.

- **Settings → Hermes chat PIN** — current PIN + new 6-digit PIN + **Save**, with inline
  saving/success/error states and Enter-key submit. On success the new PIN is remembered in the browser.
- **`POST /api/chat/pin/change`** — validates the current PIN (constant-time compare), throttles wrong
  attempts per IP (same lockout as chat), validates the new PIN, refuses a no-op PIN, and writes
  `chat.pin` to `config.json` atomically before reloading config. PINs and request bodies are never logged.
- **Stale-PIN recovery** — a chat send rejected with 401 clears the stored PIN and opens the keypad so you
  can enter the new one.
- **Shell cache v12** — service worker cache bumped for the new Settings markup (6-digit PIN validation).
- **Windows installer** — rebuilt as `dist/Inkwell-Setup-1.3.1.exe`; Android build `inkwell-1.3.1.apk`;
  README updated.

## v1.3.0 — 2026-12-18

Companions release: the mascot is now an interactive little buddy, and you pick from five characters.

- **Five companions** — Inky (the squid), Mochi (the ginger cat), Bloop (the slime), Watt (the little robot)
  and Pip (the owl), each with its own 8×3 sprite sheet, moods, voice and lines. Art by Episteme.
- **Settings → Companion picker** — five tiles with live theme-tinted previews between Appearance and
  Behaviour; the choice is remembered per device. Selecting a tile swaps the mascot live, lets it greet
  and keeps the mascot visible beside the sheet on wide screens (in portrait the picked tile hops).
- **Interactions** — tap to boop; double-tap toggles speech bubbles; hold ~0.5 s to pet (looping squish,
  hearts, purr lines, pet counter with milestones at 5 / 10 / 25 / 50 / 100); 3 quick boops trigger a
  hooray burst; drag to move; mouse/pen pointer lean; gentle fidget every 18–40 s.
- **Mood particles** — floating music notes while a track plays, sparkles when the fleet is busy, zzz when
  idle; all respect `prefers-reduced-motion` (hearts and zzz stay).
- **Companion sounds** — tiny WebAudio chirps per character on boops, pets, milestones and character
  switches, with a **Companion sounds** switch in Settings → Behaviour (on by default, remembered).
- **Chat + fallback polish** — the companion cheers when a Hermes reply lands (`lines.done`), and its
  idle line replaces the old hardcoded fallback.
- **Shell cache v10** — service worker precaches the five character manifests and four new sprite sheets.
- **Windows installer** — rebuilt as `dist/Inkwell-Setup-1.3.0.exe`; README explains Companions.

## v1.2.0 — 2026-12-18

Ship-prep release: Inkwell now works with nothing installed.

- **Standalone mode** — when the PhoneBox agent isn't running, Inkwell switches to a local, stdlib-only
  collector (Windows CPU/RAM/disks/GPU via nvidia-smi/uptime, Linux `/proc` + `disk_usage`) so the Home and
  System pages still show real numbers. Media shows quiet empty states, the Fleet page explains that Hermes
  isn't connected, and Hermes chat disables itself with a clear message when the Hermes CLI isn't installed.
- **Weather location setting** — new `POST /api/weather/location` endpoint geocodes a place name via
  Open-Meteo and saves `{name, lat, lon}` into `config.json` atomically. The Settings sheet has a new
  **Location** section with a field + Save button that updates the weather immediately.
- **First-run setup** — missing `config.json` is created from `config.default.json` with a random 6-digit
  chat PIN (printed once at startup); missing `events.json` is created empty. New launcher flags:
  `--open`, `--app` (Edge/Chrome app window) and `--pidfile PATH`, plus clearer startup URLs/firewall hint.
- **Five themes** — Ember (default), Phosphor, Cyberdeck, Limewire and Mainframe, selectable from the
  Settings sheet with live previews and per-device persistence.
- **Repo + docs** — rewritten README, MIT LICENSE, `.gitignore`, `config.default.json`, `run.sh`,
  screenshots in `docs/screenshots/`, development specs moved to `docs/dev/`.
- **Windows installer** — per-user Inno Setup installer (`dist/Inkwell-Setup-1.2.0.exe`) bundled with an
  embeddable Python runtime, desktop/Startup options and uninstall helper.

## v1.0.0

- Initial tablet dashboard: clock, weather, now playing, system stats, Hermes fleet/chat, calendar, mascot.
