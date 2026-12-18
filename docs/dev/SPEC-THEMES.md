# Inkwell — themes + Settings / Appearance sheet (5 skins)

Goal: the live app gets an **Appearance setting**: a Settings sheet (gear in the header) offering **five themes** —
the current warm one (`ember`, default) plus the four neon-green/black retro-hacker directions that were approved
as comps: `phosphor`, `cyberdeck`, `limewire`, `mainframe`. Switching applies instantly, persists per device, and
every theme must be recognisably the same direction as its comp while keeping the app's geometry, behaviour and
legibility rules intact.

Sources of truth: `SPEC.md`, `SPEC-HERMES.md`, `SPEC-POLISH*.md` still bind (layout fit, 12px min secondary text,
≥4.5:1 contrast, thresholds, recency helper). The four comps and their exact palettes/signatures are in
`C:/Users/Rubixcube/repos/inkwell/designs/01-phosphor.html … 04-mainframe.html` and the palette notes at
`C:/Users/Rubixcube/AppData/Local/hermes/skills/software-development/inkwell-dashboard/references/design-comps.md`
(read both before styling — copy the tokens, fonts, border/radius language, bar treatment, nav active state and
header treatment from the comps; adapt them to the real app's DOM, don't bolt the comp layout on).

Files you may edit: `public/index.html`, `public/style.css`, `public/app.js`, `public/mascot.js`, `public/sw.js`
(bump cache to **inkwell-shell-v8**), `README.md`. Do NOT touch `public/assets/`, `public/icons/`, `assets_src/`,
`server.py`. The detached server on :8787 is Episteme's — do not kill/restart it; run your own on `--port 8790`
and kill only that. Mock `/api/chat` in tests (no real chat turns).

## 1. Theme engine

- Themes: `ember` (current look, default), `phosphor`, `cyberdeck`, `limewire`, `mainframe`.
- `<html data-theme="…">`; persisted in `localStorage["inkwell.theme"]`; read + applied by a tiny inline script in
  `<head>` (before first paint, no flash); unknown/missing value → `ember`. No server change.
- Refactor `public/style.css` so colours/radii/fonts come from tokens (`:root` keeps ember values), then add
  per-theme token blocks `[data-theme="phosphor"]{…}` and, where a theme needs structural styling (chamfer
  clip-paths, scanline overlay, hard borders, block-shadow, double rules, slanted nav), scope those rules under
  `[data-theme="…"]` too. **Geometry stays identical across themes** (grid rows/columns, rail width, paddings,
  card sizes, nav height) — themes change skin, not layout.
- Palettes (from the comps; use these as the theme tokens):
  - **phosphor**: bg `#020604`, panel `rgba(5,26,14,.62)`, text `#c6f7d8`, bright `#effff5`, accent green
    `#41ff8c`, dim `#96dfb6`, amber `#ffc24d`, hot `#ff6f52`.
  - **cyberdeck**: bg `#020604` + 40px grid `rgba(60,255,139,.045)`, panel `#05100a`, text `#cfeeda`, bright
    `#f0fff5`, accent `#3cff8b`, line `rgba(60,255,139,.34)`, dim `#82cb9f`, amber `#ffbe4d`, hot `#ff6f52`.
  - **limewire**: bg `#050705` + faint lime radial glows, card `#0b120b→#0f180f`, text `#eaf7e2`, accent
    `#c6ff2e`, muted `#9db598`, dim `#7f9a7c`, warn `#ffb347`, hot `#ff7a45`.
  - **mainframe**: bg `#010402`, panel `#020b06`, g `#2bff7a`, g2 `#18a552`, line `#0e4226`, text `#c9f5da`,
    bright `#e9fff2`, dim `#8fd8ad`, dimmer `#5aa77b`, amber `#ffb000`, hot `#ff7a45`.
- **Signatures per theme** (must be visible on the live pages, adapted from the comps):
  - `phosphor`: mono stack (`"Cascadia Mono",Consolas,monospace`), square-ish corners (2px), scanline overlay
    (fixed, `pointer-events:none`, subtle, must not hurt legibility) + faint vignette, soft glow only on hero
    numerals/logo (never body text/bars/nav), `▸` section labels, block-cell bars (gaps via repeating-gradient /
    mask so filled cells read crisp), dotted leaders in fleet rows, active nav = dark tinted fill + 2px inset
    accent bottom line, a small shell-prompt line above the nav (static text, optional markup ok).
  - `cyberdeck`: Bahnschrift/Segoe light numerals with letterspacing, chamfered panels (cut top-right +
    bottom-left corners via clip-path, 1px accent-edge look), 40px grid backdrop, bracket status chips
    (`border-left/right:2px solid`), segmented bars, `▸` labels, slanted/parallelogram active nav plate
    (remember `isolation:isolate` when using a z-index:-1 plate).
  - `limewire`: heavy sans (700–800) numerals, 18px card radius, 1px top hairline highlight, chunky 8–10px
    rounded bars, lime pill active nav (`border-radius:999px`), BUSY = filled amber chip w/ dark text, IDLE =
    lime outline chip, OFFLINE muted, pixel LED squares (2px radius) in fleet, lime radial glow in bg.
  - `mainframe`: mono stack, zero radius, 1px `#0e4226` borders + `border-top:3px double`, block shadow
    `3px 3px 0 #031007`, `┤ LABEL ├` section headers, hard block bars, dotted rules, nav labels prefixed
    `[F1]`…`[F6]` via CSS `::before` (content per `:nth-child`), shell prompt line `SQUID@PHYXEON ~ $ inkwell`
    above the nav, `█`/`■` LED glyph feel.
  - `ember`: unchanged pixels — the existing warm theme, just tokenised.
- **Mascot**: Inky stays pixel art. In `mascot.js`, tint the drawn sprite per theme with the duotone recipe used
  for the comp sprites (Pillow formula: lum = clamp(((0.299r+0.587g+0.114b)/255 − 0.08) × 1.12); colour =
  lerp(dark, bright, lum); preserve alpha, ignore the art's own hues), cache the tinted sheet per theme, redraw on
  theme change. Palettes: phosphor (6,28,16)→(74,255,150); cyberdeck (4,24,12)→(60,255,140); limewire
  (8,22,6)→(198,255,46); mainframe (4,20,10)→(43,255,122). `ember`: original art untouched.
- Keep the status semantics identical everywhere: accent green = ok/idle, amber = busy/warm, coral/hot = high
  (≥90%). Check each theme's muted/dim text still meets ≥12px and ≥4.5:1 on its card bg.

## 2. Settings / Appearance sheet

- Header gets a **gear button** (inline SVG, 44×44 hit area, `aria-label="Settings"`, focus ring visible) placed
  next to the host pill, right side of the header.
- Clicking opens a **Settings sheet** (modal panel over the content, same overlay/backdrop pattern as the PIN
  dialog, keyboard: Esc closes, click backdrop closes, focus returns to gear):
  - Title `Settings` + close ✕.
  - Section `APPEARANCE` with **5 theme tiles** in a grid (5 across on wide, wraps on narrow): each tile is a
    live CSS mini-preview (its own bg, card, accent bar, two fake text lines, accent swatch) + theme name
    (Ember / Phosphor / Cyberdeck / Limewire / Mainframe) + one-line tag
    (`Warm · default`, `CRT terminal`, `Angular HUD`, `Bold modern lime`, `BBS / ANSI`). Selected tile has a
    clear accent border + check mark.
  - Clicking a tile applies the theme immediately (`document.documentElement.dataset.theme`), retints the mascot,
    saves `localStorage["inkwell.theme"]`; no reload, sheet stays open so you can compare.
  - Optional second section `BEHAVIOUR` if cheap: a couple of existing preference toggles (e.g. mascot speech
    on/off if `inky.setSpeech` exists, burst/animations?) — only if it doesn't add risk; do not invent settings.
  - The sheet must be usable in all five themes and at 800×1280 portrait.
- Remember: the existing PIN overlay/chat must still work; gear + sheet must not collide with the PIN pad or the
  mascot bubble. Do not disturb tab switching/pollers.

## 3. Acceptance (run it; report real numbers)

For **every theme** (5) at **1280×800** and **1316×823** (the Tab's real CSS viewport; APK ignores font scale) and
800×1280 portrait:
1. all six pages: `document.documentElement.scrollHeight` for home/music/fleet/system/calendar ≤ viewport + 8
   (hermes ≤ ~400 scroll), no horizontal overflow, zero console errors, no card `scrollHeight > clientHeight + 2`.
2. Sample contrast: computed `color` of secondary text (e.g. fleet meta, card meta) vs its card bg ≥ 4.5:1 in
   each theme (report the ratio for one muted token per theme).
3. Screenshots: `verify/themes/<theme>-home.png`, `<theme>-fleet.png`, `<theme>-system.png` (15) + `settings.png`
   (sheet open, one theme) + `settings-portrait.png`; inspect the five home shots yourself.
4. Theme switching: click Phosphor tile → `data-theme` flips & persists after `location.reload()`; garbage
   localStorage value falls back to ember; Esc and backdrop close the sheet; mascot tint changes with theme.
5. Behaviour: tab switch, music control mocks, calendar nav, mascot boop, PIN overlay + mocked chat still work
   (at least in ember and one dark theme).
6. README: "Themes & appearance" section (how to switch, where it's stored, list of themes).
7. Report: files changed, numbers table per theme, commands, honest "could not verify" list (put the report
   last; no trailing note about killing your test server).
