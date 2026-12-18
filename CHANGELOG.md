# Changelog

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
