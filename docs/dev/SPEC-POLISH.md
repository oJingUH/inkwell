# Inkwell — UI polish pass (visual QA against screenshots at 1280×800)

Context: `SPEC.md` + `SPEC-HERMES.md` still bind (tokens, security, behaviour). This pass is **visual
polish only** — do not change API shapes, server behaviour, chat/PIN logic, mascot art (`public/assets/`,
`public/icons/`, `assets_src/` are off-limits), or the six-tab structure. Files you may edit:
`public/index.html`, `public/style.css`, `public/app.js` (+ `public/sw.js` cache bump → `inkwell-shell-v5`).
The detached server on :8787 is Episteme's — do not kill/restart it; run your own on `--port 8790` and kill only
that. Test with a headless browser at **1280×800** (tablet landscape CSS viewport) and **800×1280** (portrait),
screenshots of all six pages, and look at them.

Tablet CSS viewport is 1280×800; the bottom nav is a fixed overlay. Screenshots reviewed (before-state):
`C:/Users/Rubixcube/AppData/Local/hermes/cache/scratch/pb/ui-before/*.png` (home, music, fleet, hermes, system,
calendar) — look at them first.

## Defect list (verified from those screenshots)

### A. Global
1. **Content under the bottom nav.** Every page can scroll until its last card slides under the fixed nav
   (Home fleet card bottom row, Fleet 4th row of cards, Hermes sessions list 8th row, System uptime/history).
   Fix: page scroll containers reserve `padding-bottom: nav-height + 16px (+ safe-area)` so the last element always
   clears the nav at max scroll; AND where below, make the default 1280×800 fold land cleanly (no element halfway
   cut by the nav).
2. **Dead right rail.** Card grid ends ~x=930 of 1280, leaving a ~320px empty column with only the mascot at its
   bottom → reads as a bug. Fix: make the right rail a deliberate **assistant rail** (~210–240px wide, full height
   of the content area): content grid + rail together fill ~94% of viewport width; rail has a subtle separation
   (e.g. 1px divider or very soft gradient/panel) and holds the mascot docked at its bottom with the speech bubble
   attached directly above it (bubble tail or centred over the sprite, ≥12px clearance above the nav). Header
   pill, main content and rail share the same outer gutters.
3. **Microtype too small / too dim.** All secondary text must be ≥12px CSS with ≥4.5:1 contrast on card bg:
   card labels, weather metric labels, forecast lows, legends, timestamps, captions, empty states, fleet meta,
   nav labels, "clear" link, session badges, URL text. Keep tracked uppercase for section labels but bump to 11.5–12px
   and brighten the muted tone. Primary text unchanged.
4. **Spacing rhythm:** grid gap 16px, card padding 18–20px, header→content gap ≥18px, consistent card header
   (label left, meta right, 12px).
5. **Recency strings:** one shared helper, consistent format: `just now` (<60 s), `42s ago`, `13 min ago`,
   `4 hr ago`, `17 d ago`. Use everywhere (fleet, sessions, cron, weather "Updated just now").
6. **Bottom nav:** height 64px + safe-area, labels 12px and ≥4.5:1 when inactive (active = amber label + 40px
   amber disc), icon+label vertically centred with breathing room (active disc must not touch the top edge or the
   label), whole item is the touch target, nav content aligns with the same content gutters.
7. **Scrollbar:** thin, warm-toned, visible thumb (webkit-scrollbar styles) — no jarring bright bar.

### B. Home
8. **Clock card**: "Sunrise" must never wrap (nowrap + proper `7:15 AM` nbsp); the day subpanel should not have a
   big empty gap between the DAY bar and Sunrise/Sunset — distribute evenly (space-between or tidy 2-row grid,
   values right-aligned).
9. **Weather card**: drop the redundant "Denver" under the condition (title already says DENVER) — put something
   useful there or omit; metrics into an even grid with no blank cell (FEELS LIKE / WIND / HUMIDITY / HI-LO);
   "Updated just now" per rule 5; forecast icons should differ by condition (map weathercode → sun / partly /
   cloud / rain / snow glyphs, reuse existing SVG icon set) and forecast lows must be readable (≥12px, 4.5:1).
10. **Now Playing**: title truncation mid-word ("…tried the di…") — allow 2 lines (line-clamp 2) and give the text
    block more width; prev/next ≥44px with stronger border/icon contrast, pause stays the hero; progress bar 6px
    with a brighter track; timestamps 12px readable; album art a bit larger.
11. **System at a glance — colour bug**: legend says OK <70, Warm 70–89, High 90+, but RAM at exactly 70% is teal.
    Fix threshold: `<70` teal, `>=70 && <90` amber, `>=90` coral — and the SAME helper must drive the bars on the
    System page (RAM/disk) so the legend is true everywhere. Legend 12px.
12. **Fleet card on Home**: the default 1280×800 fold must show the whole card (compacter rows ~34px, two columns
    as now, or three columns if it scans better) — no row half-hidden behind the nav.
13. **Greeting duplication**: the mascot bubble repeats "Evening, Squid" from the clock card. Bubble should be
    contextual state instead (e.g. "default is busy." / "All quiet." / "1 running session.") derived from data;
    keep the click → boop + "Hehe." interaction.
14. **Fleet statuses**: BUSY amber, IDLE teal, OFFLINE legible dim grey (contrast ≥3.5:1 for the word) — idle and
    offline must be distinguishable at a glance; offline rows stay quieter but readable.

### C. Fleet page
15. At 1280×800 all 8 agent cards must fit without a clipped row: 3 columns inside the main area (≥880px wide),
    gap 16; all four metric labels 12px, values tabular-nums (`font-variant-numeric: tabular-nums`); model line 12px.
16. Status as small pill per state (BUSY amber tinted, IDLE teal outline, OFFLINE grey outline); busy card keeps a
    crisp 3px inset amber rail (no smudgy glow); replace "—" placeholders with "no model" / "never active" (dim, 12px).

### D. Hermes page
17. **PIN overlay**: compact, content-height (no stretch to match the right column, no dead space below the keypad);
    keep 6 dots + keypad + shake-on-wrong behaviour.
18. **Chat empty state**: when there are no messages show a centred empty state in the message area (small Inky
    sprite or a simple chat glyph + "Ask Hermes anything — it runs on PHYXEON as the default profile."), disappears
    once a message exists.
19. **Dashboard card**: URL shown compact (host only, ellipsis, 12px, brighter), button 48px height, helper copy
    12px, tighter padding.
20. **Right column fit**: Dashboard card (compact) → **Cron jobs** → **Recent sessions** (show 5 newest + a dim
    "showing 5 of N" line; no expander needed). Rows 12px meta, badges uniform height/padding/contrast, title
    single-line ellipsis; row padding 10–12px. Cron rows compact (dot, name, schedule, last_status) and cron card
    must be reachable above the fold or with the page scrolled fully clear of the nav.
21. "clear" link and send arrow contrast (arrow dark `#1a1206` on amber), chips wrap with 8px gaps, 12.5px text.

### E. System page
22. Same threshold helper for RAM/disk bars (rule 11). Row seams consistent: row 1 CPU+GPU (2 cols), row 2 RAM +
    DISKS (2 cols), row 3 NETWORK + UPTIME (2 cols), row 4 HISTORY full width. Cards size to content inside a
    row (no big internal voids: CPU had a blank lower half, Uptime mostly empty) while keeping equal heights
    only where the row looks better that way — no empty half-cards.
23. **History chart**: add y-axis labels (100 / 50 / 0%) and a tiny legend (teal CPU · coral GPU), brighter
    gridlines, and an honest empty/collecting state for the first seconds ("collecting… Ns") instead of a nearly
    blank chart; the chart card must clear the nav.
24. Labels 12px readable (Temp/Power/VRAM/Fan, "Temp —" fine but dim style consistent); disk rows formatted like
    the RAM card ("724 / 953 GB · 76%").

### F. Music + Calendar
25. Apply rules 1–7 everywhere; screenshot both pages and fix whatever the screenshot exposes (alignment,
    contrast, clipping under nav, empty space, truncation).

## Acceptance (run it yourself, real output)

1. Headless browser, 1280×800 and 800×1280, all six pages: zero console errors, no horizontal overflow
   (`scrollWidth <= clientWidth`), and after scrolling each page to the bottom the last visible element's bottom
   is ≥12px above the nav top (report the measured numbers per page).
2. 1280×800 Home: fleet card fully above nav without scrolling; no "Sunris/e" wrap (measure: the Sunrise label
   element's height is one line); RAM bar class/colour matches the threshold helper (evaluate for 70 → warm).
3. 1280×800 Fleet: 8 cards, last row bottom above the nav; 1280×800 System: all cards incl. History clear of nav
   at max scroll, history has axis labels + legend.
4. 1280×800 Hermes: PIN overlay card height ≤ 430px (measure bounding rect); empty state present when log empty;
   chat flow verified with a MOCKED `/api/chat` (NO real chat turns); Cron card visible above the fold or after
   ≤1 small scroll and fully clear of nav; sessions list shows 5 + "showing 5 of N".
5. Save after-screenshots to `C:/Users/Rubixcube/repos/inkwell/verify/polish/*.png` (one per page per viewport)
   and inspect them yourself.
6. No regressions: music controls still call their endpoints, calendar month nav works, mascot drag/boop still
   works, chat history/PIN storage untouched, `sw.js` cache bumped to `inkwell-shell-v5`.
7. Report: files changed, measured numbers, commands run, honest unverified list.
