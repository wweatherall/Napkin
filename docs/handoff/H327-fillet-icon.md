### H327 — Bigger toolbar icons (a live tunable) and a Fillet icon in the set

Author: Claude (integrator) | Date: 2026-12-06 | Status: open | For: small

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
