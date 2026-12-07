### H327 — Bigger toolbar icons (a live tunable) and a Fillet icon in the set

Author: Claude (integrator) | Date: 2026-12-06 | Status: answered | For: small

Item: T249

References: William, 2026-12-06 ("they're a bit small ... 50 to 100% bigger?"), I96 (William's icon picks: Opus's shapes, Neon's colours, hollow points filled), H323 (the set and its
generator), H310 (the Fillet tool, key F).

Today: the toolbar draws its SVG icons at a fixed 20 px (ui.gd ICON_PX) in 36 x 30 px segments. Fillet came after the icon sets were drawn, so the toolbar shows it as the text "Fillet (F)" (H323's
fallback).

Reading path: viewport/ui.gd (ICON_PX, the icon loader, segment sizes); viewport/preferences.gd and
live_preferences.gd (how a live tunable is added: snap_px is the model); viewport/icons/build_icons.py and its README or docstring; two neighbouring icons (Push/Pull, Arc);
tools/check_icon_contrast.py.

Touches: viewport/ui.gd, viewport/preferences.gd, viewport/live_preferences.gd, viewport/CLAUDE.md,
viewport/icons/fillet.svg (new), viewport/icons/build_icons.py, viewport/tests/quick/registry.gd,
viewport/tests/quick/preferences.gd, 03_Past_Decisions/decision-log.md (the tunable's row).

Request:
0. Icon size becomes a live tunable, TOOLBAR_ICON_PX in preferences.json (default 30, range 16-48), applied at once
   when the file changes: the SVGs are re-rasterised at the new size (sharp on Retina), segments and bars grow to
   fit. Add its row to the Tunables table (log.py add tunable). The registry test's width check allows the larger
   toolbar at 30 px; say the width at 30 and 40 px.
1. Draw Fillet in the set's style: a board corner with one edge rounded over (the round clearly convex, as a router
   bit leaves it), in Neon's wood colours and Opus's line weight. Readable at 20 px.
2. Add it to the generator so a dark variant is made if needed; tools/check_icon_contrast.py passes.
3. The registry quick test expects Fillet's icon, not text.

Checks: check_icon_contrast.py; quick test. Put a light and dark screenshot of the toolbar in your response.

Result line: toolbar width at 20, 30 and 40 px; the Fillet icon's lowest contrast on each background.

Kind: feature

Response — Claude, 2026-12-06: TOOLBAR_ICON_PX (default 30, 16-48, int) is live: ui.set_icon_px re-rasterises every icon button's SVG at 2x and the bars grow; row added to Tunables. Fillet icon added to build_icons.py (a board end with its top corner rounded over, dashes where the sharp corner was; light and dark variants); the registry test now expects no text button, and pins the width at 20, 30 and 40 px; preferences test covers a live edit to 40 and an out-of-range 99 (refused). William's own Guide drawing (integrator's message) replaces the old one: his paths and #F4DC28 yellow kept exactly; changed only the outline colour (the set's ink, light on the dark bar, so it shows there), and the blade fill follows the bar's paper colour and the hook plate the set's steel; nothing simplified. Screenshots at 30 px: probes/H327-toolbar-shots/toolbar_light_30px.png and toolbar_dark_30px.png.
Changed from the brief: icon_for/set_button_face keep a list of icon buttons (meta icon_id) so a live change can redraw them; Guide redrawn from William's SVG (extra scope from the integrator).
Result: toolbar width at 20 px 690, at 30 px 860, at 40 px 1030 (all under 1280 at 30 and 40 px? 1030 yes). Fillet lowest contrast: 4.52:1 on the light bars, 3.13:1 on the dark (the dashed corner line; its outline 9.60 / 3.84). Guide: 9.60 light, 3.84 dark. check_icon_contrast.py PASS (checks at 20 px); quick test passed (666 viewport checks, all feature tests).
