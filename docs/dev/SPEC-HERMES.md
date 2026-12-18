# Inkwell — Hermes tab (chat + deep views + dashboard launcher)

Add a 6th tab **Hermes** to Inkwell: a chat card that talks to the real desktop Hermes agent on PHYXEON
(profile `default`, resumable named session `inkwell-tablet`), plus deep views from Hermes state (recent
sessions, cron jobs) and a launcher for the full Hermes web dashboard. This document extends `SPEC.md`
(design tokens, security rules, polling rules, mascot rules from SPEC.md still apply).

## Facts already verified on this box (do not re-discover; build on them)

1. **One-shot chat works.** `hermes -z "<message>" -c "inkwell-tablet"` runs a full agent turn in the existing
   named session and prints ONLY the final reply text to stdout (`-z` = no banner/spinner). Measured latency
   4–20 s per turn. The session `inkwell-tablet` already exists (profile `default`, source `oneshot`).
   - `--create-if-missing` is NOT a valid CLI flag (argparse rejects it). If the session is missing, hermes prints
     `No session found matching '<name>'` — bootstrap path: run `hermes -z "<message>"` (no `-c`) to create a fresh
     oneshot session, find its id read-only from state.db
     (`select id from sessions where source='oneshot' and profile_name='default' order by last_activity_at desc limit 1`),
     then `hermes sessions rename <id> inkwell-tablet`. (Prefix ids like `local-338f…` are accepted by rename;
     pass the full id.)
   - **Child env scrubbing is mandatory.** The server process may itself be launched from a Hermes session, so
     `os.environ` can carry `HERMES_DELEGATED_CHILD_CONTEXT`, `HERMES_SESSION_ID`, `HERMES_SESSION_CHAT_ID`,
     `HERMES_UI_SESSION_ID`, `HERMES_SESSION_PLATFORM`, `HERMES_CRON_SESSION`, `HERMES_KANBAN_*`. Delete all of
     those from the env dict passed to the chat subprocess (keep `HERMES_HOME`).
   - hermes launcher lookup: `shutil.which("hermes")` → fallback `%LOCALAPPDATA%\hermes\bin\hermes.exe` →
     fallback `%LOCALAPPDATA%\hermes\hermes-agent\.hermes\bin\hermes.exe`.
   - Spawn with an argv list (never a shell), `CREATE_NO_WINDOW`, `cwd = os.path.expanduser("~")`, capture
     stdout and stderr separately as UTF-8 (`errors="replace"`), honour a timeout and kill the whole process tree
     on timeout. `-z` stdout is just the reply; strip ANSI escapes and surrounding whitespace anyway.
   - Each real message costs a real model turn — keep live test messages to the minimum (see acceptance).
2. **The Hermes web dashboard cannot be iframed.** Port 9119 and its public URL `https://phyxeon.spitz-tuatara.ts.net/`
   sit behind Nous OAuth, and the tablet cannot resolve the tailnet name (no Tailscale there). So the tab offers a
   **launcher card** (URL from config, button opens it in a new browser tab) — do NOT proxy or iframe 9119.
3. **Deep-view data sources (read-only, no hermes CLI needed):**
   - Sessions: `%LOCALAPPDATA%\hermes\state.db` opened with `file:<path>?mode=ro` URI:
     `select id, title, display_name, source, message_count, last_activity_at, model, archived, hidden
      from sessions where profile_name='default' and coalesce(archived,0)=0 and coalesce(hidden,0)=0
      order by last_activity_at desc limit 14`.
     `last_activity_at` is epoch **seconds** (float) → convert to ms for the JSON. `title` is often NULL: fall
     back to `select content from messages where session_id=? and role='user' order by id limit 1` (trim to 80
     chars, newlines → space), else `(untitled)`.
   - Cron: `%LOCALAPPDATA%\hermes\cron\jobs.json` (list of objects with `name`, `schedule_display`, `enabled`,
     `last_status`, `next_run_at`). Return name, schedule_display, enabled, last_status.
   - Kanban tasks already exist on `/api/tasks` (Fleet page) — don't repeat them here.
4. The detached Inkwell server owned by Episteme is running on port **8787** from `public/` — do NOT kill or
   restart it. Use `--port 8790` for your own tests and kill only that one.

## Server contract (extend server.py)

`config.json` — add:
```json
"dashboardUrl": "https://phyxeon.spitz-tuatara.ts.net/",
"chat": {
  "enabled": true,
  "profile": "default",
  "session": "inkwell-tablet",
  "pin": "<6 digits>",
  "timeoutSec": 240,
  "maxMessageChars": 2000
}
```
Generate a random 6-digit PIN (digits only) and write it to `chat.pin`. Never print the PIN in logs, the final
report, or any API response.

New routes (all JSON; never 500):

| Route | Contract |
|---|---|
| `GET /api/chat/status` | `{"enabled":bool,"needsPin":bool,"busy":bool,"session":str,"dashboardUrl":str}` (never the PIN) |
| `POST /api/chat/pin` `{pin}` | `200 {"ok":true}` on match (constant-time compare), else `401 {"ok":false,"error":"pin"}` |
| `POST /api/chat` `{message,pin}` | `401 {"ok":false,"error":"pin"}` wrong/missing PIN (5 bad attempts per 60 s per client IP → `429 {"ok":false,"error":"locked"}`); `400 {"ok":false,"error":"empty"|"too_long"}`; `409 {"ok":false,"error":"busy"}` if a run is already in flight (single global lock, non-blocking); `504 {"ok":false,"error":"timeout"}` after `timeoutSec`; `200 {"ok":true,"reply":str,"ms":int}` |
| `GET /api/hermes/sessions` | `{"ok":true,"sessions":[{id,title,source,message_count,last_activity_at,model}]}` or `{"ok":false,"sessions":[],"error":…}` |
| `GET /api/hermes/cron` | `{"ok":true,"jobs":[{name,schedule,enabled,last_status}]}` or `{"ok":false,"jobs":[],"error":…}` |

Security: reject POST bodies > 16 KB (413); message length limit `maxMessageChars`; never log PIN or message
text (log only status + duration); chat subprocess gets argv list + scrubbed env; PIN compare via
`hmac.compare_digest`.

## Front-end

- Tab bar becomes 6 tabs in this order: **Home · Music · Fleet · Hermes · System · Calendar**; hash `#hermes`;
  icon a chat bubble (inline SVG). Active-pill styling as the others.
- Page grid (≥ 900 px): left column span 7 → **chat card**; right column span 5 → **Hermes dashboard card**,
  **Recent sessions card**, **Cron jobs card**. Below 900 px: one column, chat first.
- **Chat card**
  - header: `ASK HERMES` label + small sub `profile default · session inkwell-tablet` + status chip
    (`ready` teal / `thinking…` amber pulsing).
  - message list: height `min(48vh, 420px)`, scrolls, newest at bottom, auto-scroll on new message.
    Bubbles: user right-aligned (bg `rgba(255,179,71,.16)`, 1px border `rgba(255,179,71,.38)`), Hermes
    left-aligned (`--card2`, 1px `--edge`); text `white-space: pre-wrap`, wraps; HH:MM timestamp dim below.
  - thinking indicator: Hermes bubble with three pulsing dots + elapsed seconds counter.
  - input row: auto-growing textarea (1–4 rows) + round 52 px amber send button (arrow SVG, disabled when
    empty or thinking). Enter sends, Shift+Enter newline; don't send while thinking. Placeholder
    `Ask Hermes anything…` / while busy `Hermes is thinking…`.
  - quick chips above the input: `What's running right now?`, `How's the PC doing?`, `What's on my board?` —
    tap sends the text.
  - errors as short Hermes-side error bubbles: `pin` → open PIN overlay; `locked` → "Too many tries — wait a
    minute."; `busy` → "Still answering, one sec…"; `timeout` → "Timed out after 240 s — try again.";
    network failure → "Couldn't reach the Inkwell server.".
  - PIN overlay: covers the chat card: title `Enter PIN`, six dots, numeric keypad grid 1–9 / clear-0-backspace.
    On the 6th digit POST `/api/chat/pin`; ok → save `localStorage["inkwell.chat.pin"]` and close; wrong → shake,
    "Wrong PIN", clear. If a send returns 401 → delete the stored pin and open the overlay.
  - history: last 40 messages persisted in `localStorage["inkwell.chat.log"]` as `[{role:"user"|"hermes", text, t}]`;
    restore on load; small `clear` text button wipes it. While restoring, no animation.
  - note line under the card: `Runs the real Hermes agent on PHYXEON as profile 'default'.`
- **Hermes dashboard card**: shows the `dashboardUrl` in small dim text; big amber button
  `Open Hermes dashboard ↗` → `window.open(dashboardUrl, "_blank", "noopener")`; caption: `Full Hermes dashboard
  (chat history, kanban, settings). Needs Tailscale on this device + one Nous sign-in.`
- **Recent sessions card**: rows — title (ellipsis), source chip (`local`/`oneshot`/`cron`), `N msgs`,
  relative time (`12 min ago`); click does nothing (read-only). Empty → `No sessions yet.` Error → `unavailable`.
- **Cron jobs card**: rows — enabled dot (teal on / dim off), name, schedule, last_status (`ok` teal, else dim);
  empty → `No cron jobs.`
- **Mascot**: while a chat turn is in flight call `inky.setMood("wow")`; when it finishes recompute the normal
  mood (existing `computeMood`).
- Polling: `chat/status` not needed on a timer — call on tab open; `hermes/sessions` + `hermes/cron` every 30 s
  while the Hermes tab is visible; all stop when hidden/left. `sw.js` CACHE → `inkwell-shell-v3`.
- README: add a Hermes tab section (chat, PIN in config.json, session name, dashboard launcher caveat).

## Acceptance

1. `python server.py --port 8790` starts clean; `GET /api/chat/status` → enabled true, needsPin true, busy false,
   dashboardUrl present; PIN appears in no response.
2. `POST /api/chat/pin` wrong → 401; right PIN (read from config.json) → 200.
3. `POST /api/chat` with `{"message":"Reply with exactly: inkwell ok","pin":"<pin>"}` → 200, `ok:true`, reply
   contains `inkwell ok`, `ms` recorded. That is the ONE real message allowed — do not send more real turns.
   Verify the busy-lock code path without a second real turn if you can (e.g. hold the lock from a unit test);
   otherwise say so honestly in the report.
4. `GET /api/hermes/sessions` → ≥ 3 sessions including `inkwell-tablet`; `/api/hermes/cron` → 7 jobs.
5. Headless browser 1280x800 and 800x1280: 6 tabs render in order, Hermes tab shows chat card + 3 right-hand cards,
   zero console errors, no horizontal overflow, mascot doesn't overlap; PIN overlay appears when no pin stored;
   with `localStorage["inkwell.chat.pin"]` set, mock the `/api/chat` response (intercept/monkeypatch fetch — do NOT
   hit the real endpoint) and verify user bubble, thinking indicator, Hermes bubble, history persistence across
   reload; sessions/cron lists populated from the real endpoints.
6. Regression: Home still loads live data, zero console errors, existing 5 pages unchanged.
7. Report: files changed, commands + real output, honest "could not verify" list.
