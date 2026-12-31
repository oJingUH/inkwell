# Changelog

## v1.17.6 — 2026-12-30

Ten new companion animations, wired into the idle wander and interactions, and the pet renders above dashboard cards.

### Added
- **10 new companion animations** — `jump`, `spin`, `wave`, `yawn`, `sneeze`, `laugh`, `stretch`, `munch`,
  `dizzy`, `heart` (4 frames each; sheets grew to 256×256 = 8×8 cells, `rows: 8` in every manifest). All ten
  are callable through the companion `setAnim` / `play` API and the Pet-tab preview stage (`setAnim` / `play` /
  `anims`), and are listed in both state snapshots (`frame`, `cell`, `anims`, `cols`, `rows`).
  `mascot.js` resolves cols/rows from the manifest + sheet (no hardcoded row count) and falls back to frame 0
  for any out-of-sheet frame; accessories keep following each frame's bbox.
- **Idle wander pool** — wander pauses now pick from the classic moods plus the ten new animations
  (new ones weighted 2×); one-shots hold for their natural length, looping ones for the pause. Half the
  pauses still play the walk bob. Animation line + voice keys fire where available.
- **Interaction reactions** — after `pet` / `boop` / `treat` / `play` the companion plays a matching new
  animation (heart / laugh / wave, munch, jump / spin); stopping or finishing a focus session plays
  `stretch` / `yawn` / `wave`. The Pet-tab preview stage reacts with `heart`, `spin` and `munch`.
  Sleep / focus rules and `prefers-reduced-motion` are unchanged (no reactions while asleep or under
  reduced motion).
- **Pet renders above dashboard cards** — the companion layer (sprite + accessories) now paints above
  cards, panels, the habitat rail and theme FX overlays, while staying below the top bar, tab bar and modals.
- Version bump 1.17.6 (`inkwell-shell-v41`, Android versionCode 30).

## v1.17.5 — 2026-12-30

### Removed
- **Pet-tab Milestones row** — removed the Milestones section (obsolete accessory-unlock tiers 5 / 10 / 25 / 50 / 100 pets; all twelve accessories are free now) and the mascot's milestone celebration burst. The Pet tab keeps the Accessories chips row; boop / pet / play / treat / focus / moods / accessories / wander are unchanged.
- Version bump 1.17.5 (`inkwell-shell-v40`, Android versionCode 29).

## v1.17.4 — 2026-12-30

Two new per-pet accessories: **DJ headphones** and a **Laptop** — free, like the rest.

### Added
- **DJ headphones** (`dj`) — arching band from cup to cup over the head, bright silver 5×4 cups with
  larger teal/magenta neon pads hugging each pet's own head sides at ear level (below Mochi/Pip's
  ears, beside Bloop's dome, beside Watt's chassis).
- **Laptop** (`laptop`) — a little open laptop resting in front of each pet, fitted per pet.
- Both ship as 5 per-pet sprite variants in `public/assets/accessories/` + `accessories.json`
  (catalog now 12 items / 60 per-pet sprites; zero eye/mouth overlap across all frames). Chips
  appear automatically in the **Pet** tab from `GET /api/accessories`.
- Version bump 1.17.4 (`inkwell-shell-v39`, Android versionCode 28).

## v1.17.3 — 2026-12-30

Companions wander the dashboard while idle and play random animations; any interaction takes over.

### Added
- **Idle wander** — after ~20 s without pointer interaction (drag / tap / boop / pet), the companion
  picks a random target inside the safe roam area and walks there smoothly (40–70 px/s, 1–2 px
  steps) using the same translate position as drag. The roam area is the viewport minus HUD: the
  whole 32px cell stays visible with ≥ 8px padding, below the top bar and above the bottom nav.
  After each leg it pauses 3–10 s and plays an animation — mostly the walk bob, occasionally one of
  the existing `groove` / `wow` / `hot` / `sleep` animations — then repeats with a new target.
  Position persists under the same `inkwell.mascot.pos` storage key/shape as drag, so reload keeps
  the last spot.
- **Interaction rules** — any user drag, tap, boop or pet (and play / treat) immediately cancels the
  current wander and takes over; idle wander resumes after the same ~20 s of quiet. A sleeping
  companion (nap / focus mode, mood `sleep`) stays put and sleeps in place, and
  `prefers-reduced-motion: reduce` disables autonomous movement entirely (drag still works).
- Version bump 1.17.3 (`inkwell-shell-v37`, Android versionCode 26).

## v1.17.2 — 2026-12-30

Accessories are **free** — 10 per-pet fitted items, toggled individually in the **Pet** tab.

### Changed
- **Free per-pet accessories** — the catalog now carries 10 items, each fitted to all five pets
  (`variants: {inky, mochi, bloop, watt, pip} → {image, rect}`): scarf, hat, party hat, crown, halo,
  flower crown, wings, cape, balloon and sparkles (added Halo, Flower crown, Wings, Cape, Balloon,
  Sparkles). Everything is `at: 0` (always unlocked); a positive `at` still keeps the old per-pet
  pet-count rule. `GET /api/accessories` returns each entry's `variants` map (validated: rect inside
  the 32×32 cell + image exists under `public/`), dropping the old flat `rect`/`file` fields.
- **Tap-to-wear chips** — the Pet tab replaces the passive accessory list (and its "unlock them at
  10, 25, 50 and 100 pets" copy) with one toggle `<button>` chip per item (`aria-pressed`, label =
  item name, no "N pets" text). Worn selection is per character in `localStorage`
  (`inkwell.mascot.wear`), defaults to none, stacks multiple items in catalog order, and persists
  across reloads.
- **Accessories move with the pet** — `mascot.js` measures each frame's opaque bbox from the sprite
  cell (cached per frame) and fits worn accessories to the current frame relative to the pet's idle
  rest bbox (scale + offset anchored at the pet's bottom-centre), so hats ride the bounce, squash
  with the boop and stay attached in groove / hot / wow / sleep on all five pets; both the live
  mascot and the Pet-tab stage preview draw the per-pet variant.
- Version bump 1.17.2 (`inkwell-shell-v36`, Android versionCode 25).

### Fixed
- Home **Now playing** card no longer pushes its controls onto a second row when a track title is
  long (`.np-meta` uses a fixed flex-basis instead of `auto`), so the Home page stays at
  `maxScroll = 0` at 1280×800 and 1316×823 while music plays.

## v1.17.1 — 2026-12-30

Removed the dead companion ⚡ Energy / ♥ Happiness readouts — they were display-only with no consumer.

### Removed
- **Companion energy / happiness stats** — the rail `⚡`/`♥` pill, the Pet tab Energy and Happiness
  bars, their CSS and the `inkwell.mascot.stats` JS (accrual, ticks, `window.inkwellPet.tama` hooks).
  The ≥2-day "missed you" welcome-back line and daily-briefing follow-up stay, now driven by a small
  per-pet last-seen record (`inkwell.mascot.seen`); an existing `inkwell.mascot.stats` record is
  carried over once and then deleted on boot.

## v1.17.0 — 2026-12-30

The **art refresh** release: every pixel-art asset was regenerated from `assets_src/` — companions,
habitat scenes, accessories, moons and the app icon — finished with a new pixel wordmark and one
consistent UI icon weight.

### Art refresh
- **Companions** — all five (Inky, Mochi, Bloop, Watt, Pip) redrawn to the same contract (256×96
  sheet, 8×3 cells of 32 px, same `FRAME_SPEC` / `ANIMATIONS` / line counts); `inky.json` and
  `watt.json` regenerated to match.
- **Habitats** — the 15 scene sheets (five pets × day / dusk / night) plus `toy-ball.png` and
  `treat.png` regenerated; wall colours updated in `habitats.json`.
- **Accessories** — scarf, hat, party hat and crown redrawn with new body rects in
  `accessories.json` (scarf `[6,20,20,9]`, hat `[9,0,13,6]`, party `[9,0,13,6]`, crown `[10,0,12,6]`);
  the app reads the rects from the JSON so they stack over the new sprites unchanged. Headgear stays
  in the eye-free head band (`x=9..21`, `y=0..5`); the scarf band sits at neck height (rows 21–24),
  below every mouth and eye. Bloop's face moved up one row and its squash frames softened so no
  animation cell pushes a face pixel into the scarf band — 0 accessory/eye overlaps across all
  5 companions × 24 cells (checked per frame).
- **Squash anchor fix** — `artkit.squash_img` now anchors on the sprite's own bottom edge instead of
  row 31, so a pet with blank rows under its feet (Bloop ends at row 27) no longer drops down the
  cell during its squish frames.
- **Moons** — all eight lunar phase images redrawn (same slugs and names).
- **App icon** — `icon-512.png` and `icon-192.png` regenerated; the Windows installer icon is built
  from `icon-512.png`.
- **Build scripts** — new `assets_src/artkit.py`, `build_icon.py`, `build_brand.py`; rewritten
  `build_chars.py`, `build_inky.py`, `build_accessories.py`, `build_moon.py`, `build_habitats.py`.

### Chrome
- **Pixel wordmark** — the topbar title is the 41×7 pixel **INKWELL** wordmark (`wordmark.svg`, one
  path, `fill="currentColor"`) inlined into `index.html` and sized from CSS at 14 px (2× cell scale,
  `shape-rendering="crispEdges"`). Per-theme colour overrides still apply; the phosphor glow is a
  `drop-shadow` filter now that there is no text.
- **Normalised UI icons** — every stroked icon in `index.html` and the `ICONS` / `WMO_SVG` maps in
  `app.js` now uses `stroke-width="2"` with round caps and joins (was a mix of 1.4–2.2), so the
  tabbar, buttons, gear, mic and weather glyphs match the chunkier new art. Fill-only transport icons
  are untouched.
- **Docs** — all ten `docs/screenshots/<theme>-home.png` refreshed at 1200×750 (DPR 1) for the new art.

### Build
- Version bump 1.17.0 (`inkwell-shell-v34`, Android versionCode 23).

## v1.16.1 — 2026-12-23

The **UI legibility + delivery** release: a 12px minimum type size, readable input borders and focus
rings in every theme, proper `aria-current` on the active tab, larger close targets, unclipped
Weather/Fleet headers, gzip with ETag/304 caching for the static shell, and Android text scaling that
respects the system font size instead of clipping.

### UI fixes
- **12px type floor** — `--fs-micro` and every one-off micro label raised to at least 12px (0 declarations
  below 12px remain).
- **Input-border contrast** — new per-theme `--input-edge` token drives `.location-input`, `.pin-input`,
  `.g-num input`, `.rail-ask` and friends; minimum contrast 3.21:1 across all 10 themes (rail-ask
  3.47–3.89:1).
- **Focus ring** — 2px accent `:focus-visible` ring (2px offset) on `#chat-input` and the `.rail-ask`
  input so keyboard focus is visible on every theme.
- **`aria-current`** — moved one-at-a-time onto the active tab (`aria-current="page"`), replacing the
  static class-only marker.
- **Hit targets** — `.rt-x` close buttons are 24×24 (was smaller, hard to tap on the tablet).
- **Header truncation** — Weather and Fleet card headers wrap/shrink instead of ellipsis-clipping.
- **Android text scaling** — removed `setTextZoom(100)` from `MainActivity.java`; the WebView now honours
  the system font scale and the shell wraps instead of clipping at 100/130/200% (verified in emulation;
  long labels ellipsis/line-clamp by design).

### Delivery & build
- **Static gzip + cache** — the stdlib static handler serves gzip (HTML/CSS/JS/manifest/SVG) when
  `Accept-Encoding` admits it, with `Vary: Accept-Encoding`, `Cache-Control: no-cache` and ETag/304;
  four shell files 490,774 B raw → 108,093 B gzipped (~78%).
- Version bump 1.16.1 (`inkwell-shell-v32`, Android versionCode 22).

## v1.16.0 — 2026-12-21

The **native connector** release: Inkwell now collects PC metrics, media/now-playing/album art/volume and
the Hermes fleet itself, in one process — **PhoneBox is retired** (no local agent on `127.0.0.1:8765`, no
compatibility shim). GPU usage now reads the Windows GPU Engine performance counters so the number matches
Task Manager.

### Native connector (PhoneBox retired)
- **One process, mode `local`** — agent mode is gone: `AGENT`, `agent_fetch`/`agent_json`, the dual
  state poller, `INKWELL_AGENT_URL`, `/api/info`, `run_adb_reverse` and the agent calendar fetch are
  removed. `/api/health` returns `{ok, host, version, mode: "local"}` (no `agent` key) and the server
  makes **no connections to `127.0.0.1:8765`**.
- **In-process collector (~1 s)** — CPU, RAM, disks and uptime as before, plus network bytes/s
  (`iphlpapi` `GetIfTable` ctypes, 1 s delta, skips loopback/WFP filter miniports) and an ICMP ping
  to `1.1.1.1`.
- **Media, album art and volume** — a single resident helper child
  (`connector/media-helper.ps1`, PowerShell 5.1, JSON lines on stdin/stdout, `CREATE_NO_WINDOW`,
  auto-restart) reads the Windows media session via GlobalSystemMediaTransportControlsSessionManager
  (title, artist, album, playing, position/duration, canSeek; playpause/next/prev/seek) and system
  volume/mute via Core Audio. The album thumbnail is cached under `%LOCALAPPDATA%\Inkwell\art`
  (bounded to the newest 20 files) and served by `GET /api/art?v=<artId>` (`204` when missing).
  If the helper dies or is absent, `/api/state` degrades cleanly (`media: null`,
  `audio.canControl: false`, transport/volume return `{ok: false}`) and never returns 500.
- **Fleet / Hermes** — `/api/work` is built locally from the Hermes `state.db` files (agents, live
  sessions; same field names as before so the Fleet page needs no redesign; the `github` block is
  dropped). Without Hermes: `hermes.online: false`, `agents: []` and "Hermes not detected" on Home.
- **Spectrum is ambient only** — `/api/spectrum` returns a constant not-shown payload; the Music
  spectrum is an ambient animation that lights up whenever a track plays (not a live audio analyser).
- **Calendar** — local events + Google + US federal holidays; agent-supplied events are gone.

### GPU usage that matches Task Manager
- **Utilization from Windows GPU Engine counters** — in-process ctypes PDH
  (`\GPU Engine(*)\Utilization Percentage`), summed per adapter with the busiest-engine rule and capped
  at 100. It tracks Task Manager (and `Get-Counter`) instead of `nvidia-smi`'s `utilization.gpu`, which
  reads bogus values on an idle card.
- **nvidia-smi stays, but only for details** — one cached (≤2 s) query in the collector thread supplies
  name, temperature, power/power limit, VRAM, fan and clock; `utilization.gpu` is never read.

### Docs & build
- README rewritten for the single-host app (PhoneBox/optional-agent section and the "Needs PhoneBox
  agent?" column removed; requirements are just Windows + the bundled Python; Music troubleshooting now
  says to start a player that publishes a Windows media session).
- Installer stages `connector/media-helper.ps1` into `%LOCALAPPDATA%\Inkwell\connector\`.
- Version bump 1.16.0 (`inkwell-shell-v31`, Android versionCode 21).

## v1.15.0 — 2026-12-19

The **scrollable panels + newest 15 emails** release: long lists now scroll inside their card (theme
scrollbar, fade cue on any edge that hides more content, scroll position kept across polls) so the page
itself never scrolls, and the Calendar's mail card is now an **Inbox** showing the 15 newest inbox
messages (read and unread).

### Scrollable panels
- **One inner-scroll pattern (`.panel-scroll`)** — the list inside each card scrolls, never the card:
  thin theme scrollbar (`--scroll-thumb-hover`, transparent track, no arrow buttons), `scrollbar-gutter:
  stable`, `overscroll-behavior: contain`, `min-height: 0`, and a CSS `mask` fade cue (`.fade-top` /
  `.fade-bot`) toggled by JS only on an edge that actually hides more content. A short list that fits
  draws no thumb and no fade. Rail height `calc(100dvh - 149px)` keeps every page at `maxScroll = 0`.
- **Where it applies** — Inbox `#cal-mail` (max-height 215px), Upcoming `#cal-upcoming` (280px),
  Fleet tasks `.task-scroll` (250px), Fleet live sessions `.sess-scroll` (250px), Fleet agents
  `.fleet-agents` (306px, scrolls at 11+ agents), Home fleet `#home-fleet` (132px), Hermes cron
  `#hermes-cron` (200px), Hermes recent sessions `#hermes-sessions` (250px), System Disks
  `.disks-scroll` (94px — 2–3 drives fit, 5 drives scroll inside the box), and the Pet milestones /
  accessories chip strips (56px, wheel-scrollable but not tab stops).
- **Scroll position survives polls** — the Inbox skips DOM rebuilds when the row signature is
  unchanged (same nodes, untouched scroll), and every other panel saves/restores `scrollTop` around
  its re-render (`refillScroll` for whole-element bodies, `data-scroll-key` capture/apply for the
  Fleet grid).
- **Keyboard** — scrollable lists are focusable (`tabindex=0`, `aria-label`, `:focus-visible` ring in
  the theme accent) so arrow / PageUp / PageDown / Home / End work; the read-only Pet chip strips opt
  out with `focus: false`.
- **Verified** — all 7 tabs at 1280×800 and 1316×823 with full data: page `maxScroll = 0`, panels scroll
  internally with correct fade cues; 10 themes including the light Drafting Paper card; zero console
  errors.

### Inbox — newest 15 emails
- **Server (`/api/mail`)** — fetches Gmail `in:inbox` with `maxResults=20`, sorts by `internalDate`
  descending (id tiebreak) and keeps the **15** newest messages, read + unread. Each item gains
  `unread: bool` (from `labelIds`), and the payload gains an additive `unreadItems` array
  (`id`/`from`/`subject`/`ts`). `unread` stays the INBOX total (`messagesUnread`); `googleStatus` and all
  existing keys are unchanged.
- **Announcements & connect baseline** — the announcement block and the Google connect baseline now
  read `unreadItems`, so **only new unread mail announces** (a newly arrived read message never does),
  and connecting does not announce your existing unread mail.
- **Calendar Inbox card** — card label is now **Inbox**; `#mail-count` remains the unread-count pill;
  rows show the 15 newest inbox messages newest-first (sender, subject, snippet, time). Unread rows get
  an accent dot with `aria-label="Unread"`, a bold sender and `--ink` text; read rows use `--dim-text`
  (≥ 5.89:1 on every theme). Rows are read-only (opening mail is out of scope). Loading, empty
  (`No mail in your inbox`), disconnected (`Connect Google in Settings to see mail`) and Google-error
  states are handled.
- **Pet companion** — unchanged shape: `N unread. Newest: <from> — <subject>.` using the newest inbox
  item (read or unread); the daily briefing still reports the unread count.
- **Docs** — README Inbox/panels sections and refreshed `docs/screenshots/ember-calendar.png`.

### Also in this release
- Service worker cache bumped to `inkwell-shell-v30` (v29 shipped in 1.14.0).
- Versions: 1.15.0 everywhere (`Inkwell-Setup-1.15.0.exe`, `inkwell-1.15.0.apk`, Android versionCode 20,
  `InkwellApp/1.15.0` user agent).

## v1.14.0 — 2026-12-19

The **US federal holidays + Android ask-bar Enter** release: the Calendar now knows all 11 US federal
holidays (with observed-date shifting) computed server-side, and Enter in the tablet ask bar now sends
the text.

### US federal holidays in the Calendar
- **Server-side holiday computation (stdlib only)** — `server.py` computes the 11 US federal holidays for
  any year: New Year's Day, Martin Luther King Jr. Day, Washington's Birthday, Memorial Day, Juneteenth,
  Independence Day, Labor Day, Columbus Day, Veterans Day, Thanksgiving Day and Christmas Day. Observed
  rule applied: Saturday → Friday before, Sunday → Monday after.
- **`/api/calendar` extended additively** — new `holidays` array of `{name, short, date, observed, shift}`
  entries for the current/next year window (plus `?year=YYYY` for surrounding years, deduped and sorted
  by observed date). Existing `local`, `agent`, `google` and `googleStatus` keys are unchanged.
- **Calendar grid** — the observed date gets a `★` badge plus a teal outline pill with the short holiday
  name; the full name and observed note sit in the cell title, and muted other-month cells mark
  holidays that spill across the month boundary. Works with Google Calendar disconnected.
- **Upcoming list** — teal-ruled `HOLIDAY` rows with the full name; shifted holidays add
  `Observed Fri, Jul 3 — falls on Sat, Jul 4`. Holiday rows are not editable/clickable.
- **Pet companion & daily briefing** — within 14 days of a holiday the companion and briefing say
  `Next up: Independence Day (observed) — in 2 d.` (or `— today.`).
- **Cross-year navigation** — prev/next month re-polls `/api/calendar?year=` so adjacent years keep
  their markers.
- **Docs** — README feature bullet + `Calendar & US holidays` section, and `docs/screenshots/ember-calendar.png`.

### Ask bar — Enter sends on Android
- **IME focus steal fixed** (Android WebView shell) — hidden (`GONE`) connect/error overlay ScrollViews
  still received window insets and their `fullScroll(FOCUS_DOWN)` listeners focused the hidden URL field
  ~150 ms after the ask-bar input opened the keyboard, so typed characters vanished and Enter/GO fired
  the wrong handler. Overlay inset listeners now early-return while the overlay is not visible, overlay
  ScrollViews block focus descendants while `GONE`, and `hide*()` clears overlay focus before focusing
  the WebView.
- **Web lane defense-in-depth** — `#rail-ask-input` gets `enterkeyhint="send"` + `autocapitalize="sentences"`
  (`#chat-input` gets `enterkeyhint="send"`); a single `submitAsk()` path now handles form submit, the
  Send button, Enter keydown, Android IME keydown 229 → keyup 13, and `beforeinput`/`input`
  `insertLineBreak`/`insertParagraph`, with a single-send guard so every Enter sends exactly once.
- **Verified on tablet R52Y303RX0P** — Gboard SEND action key, hardware `keyevent 66` and the Send
  button each produce exactly one server message; landscape Hermes chat Enter/Send unchanged; portrait
  hides the rail by design.

### Also in this release
- Service worker cache bumped to `inkwell-shell-v29`.
- Versions: 1.14.0 everywhere (`Inkwell-Setup-1.14.0.exe`, `inkwell-1.14.0.apk`, Android versionCode 19,
  `InkwellApp/1.14.0` user agent).

## v1.13.1 — 2026-12-19

The **dashboard audit cleanup**: four read-only audits (web/DOM layout, visual QA, device/Android, copy)
were turned into fixes across `public/`, `server.py`, `README.md` and the Android WebView shell. No new
features and no removed features — every page, tab, theme and route is the same, just cleaner.

### Layout, overlap & clipping fixes
- **System → History chart** — canvas axis labels and series were painted with invalid `var(...)`
  colours, so `100/50/0%` rendered pure black (invisible on dark themes, harsh on Drafting Paper) and
  the CPU line was invisible while RAM inherited GPU coral. Colours are now resolved to real theme
  values; all three series (teal / amber / coral) draw and match the legend in every theme (V-01, V-02).
- **Rail header** — `ASSISTANT` no longer runs under the chat tool button: header and tools are separate
  rows, with ellipsis fallback on the longest theme (V-03, W-03, D-05).
- **Music player card** — reworked into a two-column layout: album art left, title / artist / transport /
  progress / volume / spectrum stacked on the right; the dead right half is gone (V-04).
- **Pet → "What Inky can do"** — section headings stay on one line and all five prompt chips stay on
  one row, including in the monospace themes (V-05).
- **Fleet agent cards** — `LAST ACTIVE` no longer wraps in Phosphor / LimeWire / Mainframe (uniform card
  heights), long agent and model names ellipsize with a title tooltip, and the never-seen state reads
  `never` with a "never active" tooltip (V-06, V-07, W-05).
- **Pet → Customise** — companion taglines share a uniform one-line tag box (V-08).
- **Calendar** — grid event chips clamp to two lines instead of collapsing to "Send st…" fragments, and
  dense months keep their cell heights readable (V-09).
- **Settings → Appearance** — the ten theme-tile tags wrap on a reserved two-line box so every tile ends
  on the same baseline (V-10).
- **System tab** — the threshold legend is anchored under a proper heading row instead of floating raw
  above the metric cards (V-11).
- **Rail** — the timers list scrolls and keeps all chips reachable (20-timer stress fixture); the stats
  chip is pinned above the mascot on tall pages (Fleet / Hermes); the rail stays viewport-height so tall
  pages don't stretch the habitat (W-02, W-04, D-04). `html, body` use `overflow-x: clip` instead of
  `hidden`, so the rail's `position: sticky` actually sticks on long pages (D-10: top 59 px at Fleet
  bottom, ASSISTANT/mood/stats/ask bar stay in view).
- **Narrow / portrait** — the rail hides at ≤1023 px (was 899), weather stats go two-column under
  1168 px, music transport buttons stay fully tappable at 899 px, and the fixed portrait mascot is
  hidden at ≤1023 px where it sat on top of the full-width cards (fleet timestamps, pet tiles, cron
  rows) (W-01, W-06, D-09). A `max-height: 600px` rule hides the mascot and drops the rail's
  460 px min-height when the soft keyboard shrinks the viewport (~419 px), so it no longer floats over
  the rail HUD and ask bar.
- **Ask bar touch targets & a11y** — `#rail-ask-send` and `#rail-ask-mic` are 44×44 CSS px (were
  40×40, D-12); the mic is a plain button with an accessible name (`aria-label` + `.sr-only` label
  span, no `aria-pressed` ToggleButton mapping) so the WebView exposes it next to Send.
- **Hermes PIN prompt** — now modal: the scrim fills the chat card, the overlay covers it exactly and
  the chat children behind are `inert` (W-07, D-03).
- **Chrome nits** — Cyberdeck's active tab label clears the pill clip edge (D-08), the Settings gear
  keeps its top border (D-07), the weather card header stays one line (D-06).
- **Screenshots** — all ten `docs/screenshots/<theme>-home.png` refreshed at 1200×750 (DPR 1) to match
  the cleaned-up layout.

### Copy & string fixes (C-01 … C-62, consistency D-1 … D-10)
- Fleet task board reads the seven status groups (`In progress / Ready / To do / Blocked / In review /
  Scheduled / Triage`) and drops the stray chip; `created …` / `of 30` wording; explicit
  "Board unavailable — pick another board" and "Sessions / Cron jobs unavailable" states.
- Errors and empty states are full sentences with consistent punctuation; Google disconnect text is
  shared across Settings, mail and calendar (`googleErrText`), and server timeout/network errors map to
  plain sentences.
- Numbers and units: `1 event`, `9,999+` with tooltip, `in 24 days`, `42 sec ago`, `91 days ago`,
  `100% / 50% / 0%`, `60°C`, `High / Low`, `· N pets`, `tokens`, `No model`, `Busy / Idle / Offline`
  (raw slug in tooltip), `OK / Failed`, `Showing`, `Best circuitry.`, `LimeWire`, `60°C`, weekday casing.
- Naming and consistency: all UI text says **Pet** (never "Companion"), `Ask your pet`, `Enter your
  chat PIN` / `Wrong PIN — try again.`, `Tap an example…`, `Thinking…`, `Clear`, `Reconnect Google`,
  `Settings → Behaviour`, `Lead time`, `Quiet hours`, `♥ Happiness`, `Pet Inky`, `Host`/`hostName()`,
  `Hermes Agent profile: default`, README + Android README + manifest tagline fixes.

### Android WebView fixes
- **Keyboard no longer overlays the WebView** (D-01): an `OnApplyWindowInsetsListener` applies the IME
  inset as bottom padding so the page reflows — Hermes chat input/Send/chips, the Pet name field and
  the tab bar all stay above the keyboard, and focused fields are scrolled into view.
- **Back button** (D-02): dismisses the IME first, ignores `location.hash` tab history and backgrounds
  the app instead of walking back through tabs.
- **External "← Inkwell" pill** (D-11): compact 48 dp touch target that no longer covers the page title.
- Android copy fixes (C-04, C-17) and README corrections; `InkwellApp/1.13.1` user agent.
- Known nit carried over: the mascot canvas still animates off-screen (D-13, info only, no errors).

- Service worker cache bumped to `inkwell-shell-v28`.
- Versions: 1.13.1 everywhere (`Inkwell-Setup-1.13.1.exe`, `inkwell-1.13.1.apk`, Android versionCode 18).

## v1.13.0 — 2026-12-19

- **Moss** (`moss`, "Forest Canopy") — the **fifth green theme** and tenth overall: a misty forest at
  dawn with deep matte greens, a sage leaf accent, sunlit amber secondary and warm cream ink. Soft
  20/14 radii, low-glow cards, leaf→sage→sun gradient bars, a subtle leaf-dapple light in the top-right
  corner, and a Settings tile preview. Deliberately not neon: no scanlines, no grid, no glow overload.
- **Themes** — ten themes again, with the top row of the Settings picker now all green: **Phosphor,
  Cyberdeck, LimeWire, Mainframe, Moss**; second row **Ember, Sakura, Abyssal, Drafting Paper, Sunset
  Drive**. Default stays Ember (an invalid stored theme still falls back to Ember).

## v1.12.1 — 2026-12-19

- **Themes** — dropped **Brass & Leather** (`brass`) because it read too close to Ember; nine themes
  remain (an old stored `brass` preference falls back to Ember). The picker now leads with the four
  green themes: **Phosphor, Cyberdeck, LimeWire, Mainframe**, then Ember, Sakura, Abyssal, Drafting
  Paper and Sunset Drive.

## v1.12.0 — 2026-12-19

A full **UI refinement pass**, **five new themes** (ten in total, including the first light one) and
the **refined companion art** — redrawn sheets, painted accessory sprites and polished habitats.

- **UI refinement (chrome only, geometry untouched)** — one type scale (tracked uppercase
  micro-labels, 12px labels, 12px meta, tighter label line-height), a shared radius scale (cards keep
  their `--radius`, inner surfaces take `--radius-inner`), a 1px top sheen on every card, a shorter
  header bar with the host chip reading as a status chip, a 2px accent indicator over the active tab
  plus hover/press states on the tab discs, one press scale for buttons, a global `:focus-visible`
  ring that closes the gaps on tabs, transport buttons and chips, bar thresholds driven by shared
  `--lvl-*` tokens (fill and legend can never desync), and real loading (pulsing dot) / empty (dashed
  note) states instead of bare grey text. No grid column, gap, padding, rail width or tab-bar height
  changed; `maxScroll` is 0 on Home / Music / System / Calendar / Pet at 1280×800 and 1316×823 in all
  ten themes.
- **Five new themes** — `sakura`, `abyssal`, `brass`, `drafting`, `sunset`, each with a full token
  set, a structural skin and a Settings tile preview:
  - **Sakura** — Hanami: dusk plum, blossom pink, warm cream, petal speckle, 24px cards with a pink
    label rule.
  - **Abyssal** — Deep Sea: midnight navy, bioluminescent cyan, coral, hairline borders, sonar rings.
  - **Brass & Leather** — Victorian workshop: leather browns, brass gold, engraved double rules and
    corner rivets, small-caps serif labels.
  - **Drafting Paper** — the light theme: ivory graph paper, navy ink, blueprint-blue title-block
    edges, mono labels; body ink 13.45:1 on cards, every text pair ≥ 4.94:1.
  - **Sunset Drive** — Outrun: deep violet, magenta→amber gradient bars and card rules, neon-outline
    chrome, a striped sun behind the companion.
  Existing five themes keep their palettes (the refinement only inherits the new tokens). Settings →
  Appearance now shows a 5×2 grid of ten live previews and the sheet scrolls; the pre-paint script in
  `index.html` knows all ten slugs so a stored theme paints on the first frame with no flash.
- **Repository of theme lists** — `THEMES` / `THEME_META` in `app.js`, the inline pre-paint array in
  `index.html`, the `html[data-theme]` blocks + skins in `style.css`, the `.tp[data-preview-theme]`
  preview tokens and the Settings tiles.
- **Refined companion art** — all five character sheets redrawn with 4-tone ramps and cleaner faces
  (same 24-frame 256×96 layout, same animation kinds and lines); the four accessory sprites (scarf,
  hat, party hat, crown) are painted 32×32 PNGs with a rect per accessory in
  `public/assets/accessories/accessories.json` that matches each sprite's bounding box — they render
  on all five companions at the 10 / 25 / 50 / 100 pet milestones; all fifteen habitat scenes (5
  companions × day / dusk / night) polished with depth layers, beams, caustics and contact shadows.
- **Shell cache v24** — service worker cache bumped for the new `style.css` / `app.js` / `index.html`;
  versions bumped to 1.12.0 (`Inkwell-Setup-1.12.0.exe`, `inkwell-1.12.0.apk`, Android version code 15).
- **QA notes (v1.12.0 review pass)** — all ten themes checked at 1280×800 and 1316×823: zero console
  errors, no horizontal overflow, smallest text pair per theme ≥ 4.76:1 (Drafting Paper body ink
  13.45:1 on cards), Settings shows ten live tiles in a 5×2 scrolling sheet with Esc/✕ close and live
  theme switching, pet sheets animate on all five companions, accessories render at the 10 / 25 / 50 /
  100 milestones with rects matching the sprites, and the existing features (ask bar + mic, timers,
  Fleet board picker, Pet tab, focus ring, invalid theme → ember) all still pass. Known non-blocking
  nits carried over: the mono themes' weather label can wrap to two lines at 1280×800 (reduced vs
  v1.11.0, not a regression), the rail label meets the habitat tools in mono themes, and the Sunset
  Drive tile's tag wraps making row 2 of the Settings grid 15px taller.

## v1.11.0 — 2026-12-19

A dedicated **Pet** tab that brings the companion, its features and its controls onto one page.

- **7th tab** — Pet joins the tab bar (Home, Music, Fleet, Hermes, System, Calendar, Pet) with a paw
  icon; the bar stays single-row at 1280×800, 1316×823 and 800×1280.
- **Companion card** — large animated preview of the chosen buddy, rename field, mood / energy /
  happiness bars, pet milestones (5 / 10 / 25 / 50 / 100) and accessories (when accessory art is
  installed; graceful placeholder otherwise), plus a one-tap action row: **Pet** (heart burst, stats
  bump, milestone), **Play**, **Treat**, **Nap**, **Wake** and **Focus** (starts/cancels a 25-minute
  focus session).
- **What Inky can do** — a plain-language card listing Ask (typing or the mic), timer/reminder
  phrasing, focus sessions, the daily briefing and smart barks, with tappable examples that fill the
  ask bar (or start the action directly on portrait where the rail is hidden).
- **Stats & history** — timers active, total pets, plays, treats, focus sessions today + streak, and
  days together from the first-seen date (new `inkwell.mascot.history` `{firstSeen, plays, treats}`).
- **Customise** — the same five companion tiles, rename and the sound + smart-barks toggles mirrored
  from Settings, sharing the exact same localStorage keys and staying in sync both ways.
- **Shell cache v23** — service worker cache bumped; versions bumped to 1.11.0
  (`Inkwell-Setup-1.11.0.exe`, `inkwell-1.11.0.apk`, Android version code 14).

## v1.10.0 — 2026-12-18

Tamagotchi-lite layer for the companion: stats, missed-you, accessories, rename and milestone rewards.

- **Energy & happiness stats** — `localStorage` `inkwell.mascot.stats` stores `{charId: {energy, happy,
  lastSeen}}` for each companion (new companions start at 70 / 65). Energy drops ~4/h while awake and
  recovers ~12/h while resting (napping, focus sessions or dashboard closed); happiness rises with
  boops (+1), petting (+4), treats (+6), play (+8) and focus completion (+2), and drifts down 1/h when
  the dashboard is unused (floor 15, never guilt-tripping). A tiny `⚡ N  ♥ N` pill sits in the rail.
- **"Missed you"** — after 2+ days away the companion greets you on arrival with the manifest greeting
  plus a small welcome-back bubble (no guilt), and the daily briefing waits its turn. Shown once per
  return (`lastSeen` refreshed on load).
- **Accessories** — pet-milestone unlocks (scarf 10, hat 25, party hat 50, crown 100) rendered as
  32×32 sprite overlays on the pet canvas. Art is the art lane's: the server scans
  `public/assets/accessories/` (`GET /api/accessories`), code renders only what exists and degrades
  silently when the folder is absent.
- **Pet rename** — Settings → Companion has a name field (`inkwell.mascot.name`, max 20 chars,
  default = manifest name); greetings and bubbles use the name (`{name}` supported in lines).
- **Milestone reward loop** — petting to 5 / 10 / 25 / 50 / 100 pets triggers a hooray burst with
  hearts and sparks (plus `"<Accessory> unlocked! ♥"` when new art becomes available). No timers, no
  nagging.
- **Android "← Inkwell" pill** — when the WebView leaves the Inkwell origin (e.g. the Hermes
  dashboard or Tailscale sign-in), a floating `← Inkwell` pill appears top-left; tapping it returns
  to Inkwell and clears external history, and hardware BACK off-origin returns to the dashboard too.
  Hidden on Inkwell tabs and over the connect/error overlays.
- **Shell cache v22** — service worker cache bumped; versions bumped to 1.10.0 (`Inkwell-Setup-1.10.0.exe`,
  `inkwell-1.10.0.apk`, Android version code 13).

## v1.9.0 — 2026-12-18

Daily briefing, focus sessions and mascot moods for the companion.

- **Daily briefing** — the first interaction of the day (first open, first tap/keypress on the
  dashboard, first pet tap, or first ask) shows a 2–3 line bubble with weather, the next event,
  unread mail and running timers, built from the same `petSummaryParts()` code path as "what's up"
  (`petSummaryText()` unchanged; `petBriefingText()` joins the parts with newlines). Shown once per
  local day, stored in `localStorage` `inkwell.briefing.date`; a new day on an always-on dashboard
  briefs on the next interaction or ask (a `what's up` first ask is answered by the briefing itself).
- **Focus sessions** — `focus` / `focus 25` / `focus 45` (default 25 min; `focus 1h`, `focus session 30`
  also parse) creates a `kind:"focus"` timer in `/api/timers` (server now preserves `focus` alongside
  `timer`/`remind`); the companion naps (sleep frames + zzz) while a `🎯 Focus` chip counts down, and
  `focus cancel` stops it. On completion: chime + `Focus done — stretch. 💪`, the pet wakes, the session
  is logged in `inkwell.focus.log`, and a stats chip shows `🎯 N today · 🔥 N days` streak
  (consecutive days with a session). `parseFocusIntent()` handles cancel/units/bounds.
- **Mascot moods** — persistent `inkwell.mascot.mood` state (`happy` / `neutral` / `sleepy` /
  `excited`) computed from boops, pettings, plays, treats, focus sessions, time of day and dashboard
  idle time, with 0.05/min decay and a 60 s refresh. Idle remarks now pick from mood-appropriate lines
  (`MOOD_LINES` fallback + optional manifest `lines.mood.<mood>`), and a small `mood: <mood>` label
  sits in the rail header.
- **Idle boost** — after 10 minutes with no dashboard interaction the companion fidgets (6–14 s) and
  roams (12–28 s) more often, even briefly waking from its auto-sleep (sleepwalk/nap rules intact
  otherwise).
- **Fleet Tasks board picker** — the Tasks card now lists the live kanban boards (`GET /api/boards`)
  and fetches tasks per board (`GET /api/tasks?board=<slug>`, falling back to the active board and
  ignoring unknown board names); a theme-styled picker in the Tasks card header remembers the chosen
  board in `localStorage` `inkwell.tasks.board` and hides itself when only one board exists.
- **Shell cache v21** — service worker cache bumped; versions bumped to 1.9.0 (`Inkwell-Setup-1.9.0.exe`,
  `inkwell-1.9.0.apk`, Android version code 12).

## v1.8.0 — 2026-12-18

Voice input for the pet assistant — talk to Inky instead of typing.

- **Voice input on Ask Inky** — a mic button (`#rail-ask-mic`, inline SVG, hidden unless a backend is
  available) sits between the input and send in the Ask Inky bar. Tap once to listen, tap again to
  finish: the live transcript shows in the input placeholder while listening, the final text is
  normalised (trimmed, whitespace collapsed, 200 chars) and submitted straight through `askPet()` —
  timers, local answers and the Hermes fallback work exactly as typed. Cancel with Esc, closing the
  bar, submitting, or backgrounding the tab; pulsing mic (reduced-motion aware), `Stop listening` aria
  state, per-code notices (`Didn't catch that — try again`, `Voice needs a connection`, `Mic
  unavailable`, …), and a 20 s session / 6 s stop watchdog so a dead bridge can never leave the bar
  stuck listening. If the user denies the microphone or the device can't recognise speech, the mic
  hides for the session and typing is unaffected.
- **Native speech bridge** — the Android app injects `window.inkwellVoice` (`available()`,
  `start()`, `stop()`, `cancel()`) and calls `window.inkwellVoiceOn({type:'partial'|'final'|'error'|
  'end', …})` for events; `SpeechRecognizer` on the main thread with partial results, a 5 s stop
  watchdog, the full `ERROR_*` → code mapping, `RECORD_AUDIO` runtime permission (requested on first
  tap, denial degrades cleanly) and `<queries>` package visibility for `RecognitionService`.
- **Browser fallback** — where the Web Speech API exists in a secure context (Chrome/Edge on
  `http://localhost`) the mic drives `SpeechRecognition` directly (`interimResults`, mapped
  `onerror` codes, per-session token so stale callbacks are ignored). On plain `http://<ip>` without
  the upgraded APK the mic stays hidden and the bar behaves exactly like v1.7.0.
- **Shell cache v20** — service worker cache bumped; versions bumped to 1.8.0 (`Inkwell-Setup-1.8.0.exe`,
  `inkwell-1.8.0.apk`, Android version code 11).

## v1.7.0 — 2026-12-18

Pet assistant — Ask Inky, server timers/reminders and smart barks.

- **Ask Inky panel** — a speech-bubble button in the habitat tools opens a compact ask bar in the
  Assistant rail (`#rail-ask`, Esc closes it). `askPet()` parses timer/reminder phrases, cancel and
  help intents, answers weather / time / next event / mail / summary / music locally, and falls back
  to Hermes chat (`style:'pet'`, 40 s timeout, PIN-aware, cleaned 220-char replies) in a companion bubble.
- **Timers & reminders API** — `GET /api/timers`, `POST /api/timers` and `POST /api/timers/cancel`
  backed by `timers.json` (thread-safe, prunes >24 h expired, max 20, 5 s–24 h / 7-day bounds).
- **Timer chips + firing** — live `mm:ss` chips in the rail (soonest 4, cancellable) with server-clock
  skew correction, 10 s polling while visible, alert bubble (`Timer's up!` / `⏰ label!`), WebAudio
  chime (muted with companion sounds), mood flash and a persisted fired-id guard.
- **Smart barks** — throttled remarks (5 s throttle, 120 s global and per-rule cooldowns, quiet hours
  23:00–07:00, speech + `Smart barks` setting): rain/snow, high RAM, full disk, sunrise/sunset, full
  moon and agent-finished. New Settings → Behaviour checkbox (`#set-barks`).
- **`/api/chat` pet style** — optional `"style":"pet"` appends a plain-text two-sentence instruction to
  the Hermes prompt server-side.
- **Shell cache v19** — service worker cache bumped; versions bumped to 1.7.0 (`Inkwell-Setup-1.7.0.exe`,
  `inkwell-1.7.0.apk`, Android version code 10).

## v1.6.0 — 2026-12-18

Lunar phase panel — the Home weather card now swipes between Weather and Moon.

- **Swipeable Weather / Moon card** — the weather card is a two-page pager with dots (click, Left/Right
  keyboard) and pointer drag/swipe; `#wx-updated` hides on the Moon page and the card keeps one height
  across pages. Reduced motion flips pages instantly, and the pager never triggers the tab swipe.
- **Moon page** — phase sprite from `public/assets/moon/` (72 px) with phase name, `% lit · Day N of 29.5`,
  next full / next new blocks (date + days away) and a 5-night strip (weekday, sprite, illumination).
  Falls back to "Moon data unavailable" when `moon` is absent.
- **Moon data in `/api/weather`** — computed locally in `server.py` with stdlib math (truncated Meeus
  "Phases of the Moon", no extra network calls): `phase`, `ageDays`, `illum`, `name`, `slug`, `waxing`,
  `nextFull`, `nextNew` and a 5-day `days` preview, wrapped in try/except.
- **Shell cache v18** — service worker cache bumped for the new client code.
- **Installer / APK** — versions bumped to 1.6.0 (`Inkwell-Setup-1.6.0.exe`, `inkwell-1.6.0.apk`,
  Android version code 9); README updated.

## v1.5.0 — 2026-12-18

Companion habitats — each buddy gets its own little room behind the assistant rail, plus toys and treats.

- **Companion habitat in the Assistant rail** — the rail now shows a pixel-art habitat for the current
  companion (Inky's Aquarium, Mochi's Windowsill, Bloop's Mossy Grove, Watt's Charging Nook, Pip's
  Moonlit Branch) with **day / dusk / night** lighting driven by local time, a wall-colour fill above
  the art, and a compact weather chip (icon + temperature) when weather is available. Falls back
  cleanly when weather is missing; hidden automatically under 900 px where the rail is hidden.
- **Toy + treat buttons** — top-right of the habitat: **Throw a toy** (fetch: ball drops in, the
  companion hops to it, bats it, sparkles) and **Give a treat** (snack drop-in, boop + groove frames,
  hearts). Both reuse companion speech lines (`play` / `treat`) and voices, respect reduced motion,
  and are cancelled cleanly by tapping the companion.
- **Free-roam + naps** — every 45–110 s an idle companion may wander ±26 px within the rail and
  occasionally nap for 18–30 s. Never roams when dragged out of the rail, returns home on resize/mood
  changes/touch, and never touches the saved drag position.
- **Character lines** — manifests now include `lines.play`, `lines.treat` and `lines.roam`; the
  built-in fallback lines match Inky's.
- **Shell cache v17** — service worker cache bumped for the new client code (habitat art stays under
  `/assets/` and is not added to the shell).
- **Installer / APK** — versions bumped to 1.5.0 (`Inkwell-Setup-1.5.0.exe`, `inkwell-1.5.0.apk`,
  Android version code 8); README updated.

## v1.4.0 — 2026-12-18

Google Calendar + Gmail (optional, read-only) — your calendar, your unread mail, and a companion that
speaks up when something is coming up or a new email lands.

- **Google (Calendar + Gmail) in Settings** — new section after Location with a live status line,
  Client ID + Client secret fields (secret masked, "saved — leave blank to keep"), **Save**,
  **Connect Google / Reconnect** and **Disconnect** buttons, and compact announcement controls
  (announce upcoming events / new email, lead minutes, quiet-hours start/end).
- **Read-only OAuth 2.0 + PKCE** — `GET /api/google/status`, `POST /api/google/config`,
  `POST /api/google/connect` (S256 PKCE, `access_type=offline`, `prompt=consent`, opens the sign-in
  browser on the server PC), `GET /api/google/callback` (self-contained dark success/error page) and
  `POST /api/google/disconnect`. Scopes are only `openid email`, `calendar.readonly`, `gmail.readonly`.
  Secrets/tokens live only in `config.json` `google` and are never returned by `/api/*` or logged
  (`/api/config` strips the whole section). Tokens auto-refresh; a 401 retries once after a forced
  refresh; `invalid_grant` sets `needsReconnect` + a short error while the endpoints still answer 200
  with empty data.
- **Calendar page** — merges Google events into the month grid (tooltip shows time + "Google") and the
  **Upcoming** list (local + Google sorted by real start, times shown as `Mon, Dec 22 · 3:00 PM`, next 5
  from today, past events skipped when their end is known). New **Unread mail** card under Upcoming with
  a count pill and up to 4 recent unread rows (sender, subject, relative time), plus
  `GET /api/mail` (unread inbox count from `labels/INBOX`, parsed From/Subject/snippet/date).
- **Companion announcements** — `GET /api/announcements?since=<ts ms>` serves a 20-item ring buffer
  emitted by the server: events are announced once per event `leadMin` minutes before start (real
  remaining minutes if first seen later; `0` = "starts now"), all-day Google events say "… is today"
  during 08:00–09:59, new unread mail (after the connect-time baseline) is announced once, newest first,
  one per tick. Quiet hours (wrap-around supported), 12 h old-mail catch-up, and dedupe keys live in the
  new git-ignored `google-state.json` (pruned after 3 days).
- **Background poller** — single daemon thread (`google-poller`) refreshes calendar/mail on
  `pollCalendarSec` / `pollMailSec` and evaluates announcements; endpoints evaluate on demand (throttled
  ≥ 5 s). All network failures are captured as short errors and never crash the server. `_now()` clock
  seam; `INKWELL_GOOGLE_API_BASE` / `INKWELL_GOOGLE_OAUTH_BASE` / `INKWELL_GOOGLE_AUTH_BASE` env
  overrides for local fake-Google testing.
- **Companion speech for announcements (any tab)** — global 15 s poller while visible, dedupes via
  localStorage (`inkwell.announce.ts` / `inkwell.announce.seen` last 60 ids), calls `window.inky.say()`
  with ~5.5 s bubble for events and ~4.5 s for mail, a brief `wow` mood pulse, no sounds, and nothing is
  spoken while companion speech is off (ids are still recorded as seen). Speech bubble duration is now
  optionally overridable on the mascot controller.
- **Google Calendar status chip** — the top of the Calendar card now shows a compact chip with a status
  dot: `Google Calendar · you@gmail.com · N events` (teal) when connected, plus `checking…`,
  `not configured`, `not connected — connect in Settings` and `reconnect needed in Settings` states
  (muted/amber). Tapping the chip opens Settings.
- **Shell cache v16** — service worker cache bumped for the new client code.
- **Config/docs** — `config.default.json` gains the `google` section; `google-state.json` added to
  `.gitignore` and installer uninstall cleanup; README has a new **Google Calendar & Gmail (optional)**
  section (read-only scopes, Desktop OAuth client console steps, tokens in `config.json`, Disconnect,
  announcements/quiet hours); version refs updated to 1.4.0.
- **Windows installer** — rebuilt as `dist/Inkwell-Setup-1.4.0.exe`; Android build `inkwell-1.4.0.apk`
  (parallel).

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
