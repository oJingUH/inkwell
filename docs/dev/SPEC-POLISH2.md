# Inkwell — UI polish round 2 (fit + balance fixes at 1280×800)

Round 1 (SPEC-POLISH.md) is in. Verified: zero console errors, all pages clear the nav at max scroll (last
card bottom 720 vs nav top 736), thresholds fixed (RAM 70% amber), Sunrise single line, fleet card on Home fits,
PIN overlay 303×334. Measured page heights at 1280×800 (scrollHeight, viewport 800, nav top 736):
home 803, music 821, fleet 996, hermes 1194, system 1048, calendar 803.

Fix these remaining items (same file permissions as SPEC-POLISH.md: `public/index.html`, `style.css`, `app.js`,
`sw.js` → bump to `inkwell-shell-v6`; no server.py, no assets/icons/assets_src; own test server on :8790; detached
:8787 untouched; mock /api/chat — no real chat turns).

1. **Home**: scrollHeight 803 → make it fit exactly (≤ 800, prefer 0 scroll). It's 3px over.
2. **Music**: scrollHeight 821 → fit at 1280×800 (no scroll). The player card is left-weighted: cover + transport
   cluster sit on the left of a very wide card leaving a dead right half. Re-lay it as a two-pane player that uses
   the width: large cover (≈220–240px square) on the left, right pane with title (up to 3 lines, no mid-word cut),
   artist, transport row + progress bar with times, volume row. Keep all existing controls/ids and behaviour.
3. **Fleet**: there are **10** agent cards (not 8) — the 3-column grid leaves `steward` alone as an orphan 4th row
   and the page scrolls 196px. Make it fit 1280×800 with no scroll and no orphan: 5 columns × 2 rows (cards
   ≈180–190px wide; check the 2×2 metric block still reads at 12px — tighten gaps/font only if legible), or 4×?
   choose whatever fits and looks clean; verify in the browser, don't guess. Also: the IDLE dot should be teal to
   match its IDLE pill (currently neutral), and `no model` / `never active` should share the same muted contrast
   (currently "never active" is brighter than "no model"). Offline pills must stay legible (≥3.5:1).
4. **System**: scrollHeight 1048 → fit 1280×800 with no scroll. Re-seam into 3 columns so heights add up:
   row 1 CPU · GPU · RAM, row 2 DISKS · NETWORK · UPTIME, row 3 HISTORY full width (shorter chart, ~150–170px).
   At 3 columns the cards are ≈305px wide — make the GPU metric rows wrap/fit cleanly. HISTORY keeps its y-axis
   labels, legend and collecting state. If after all that it still overflows, report the exact number.
5. **Portrait 800×1280**: re-check all six pages (max-scroll clearance ≥12px above the nav, no horizontal
   overflow, no clipped cards at fold that can't be scrolled clear).
6. **Acceptance numbers to report**: for each page at 1280×800 and 800×1280: scrollHeight, maxScroll, last card
   bottom vs nav top at max scroll, console errors. Target at 1280×800: home/music/fleet/system maxScroll ≤ 8,
   calendar ≤ 8, hermes ≤ ~400 (chat card + sessions below is fine). Save fresh screenshots to
   `verify/polish2/` and inspect the six 1280×800 images yourself before finishing.
