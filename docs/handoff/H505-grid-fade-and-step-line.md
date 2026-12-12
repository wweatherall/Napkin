### H505 — The grid comes in smoothly as you zoom; the Board history step line goes grey with a hint of green

Author: comitatus-03 (integrator) | Date: 2026-12-12 | Status: open | For: medium

Kind: feel
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: T338 (William's words, two separate things, corrected by him 2026-12-12); feedback bundles
`~/Documents/Napkin/Feedback/2026-12-11 174016` (grid, with the zoom scrolling in its replay) and `2026-12-11 173410`
(Board history, markup.png circles it); H451 (the step line); G01, G20.

Reading path: `python3 tools/READ_WILLIAMS_FEEDBACK.py "2026-12-11 174016" --no-mark` (the replay: bursts of 60 to 130
wheel ticks down then up) → `viewport/grid.gd` (the shader's `minor_fade`, `GRID_MIN_PX`, `GRID_FADE_RANGE`, the
level ladder from `Units.grid_levels`) → `viewport/property_panel.gd` `step_line_colour` → `viewport/palette.gd`.

Touches: viewport/grid.gd, viewport/units.gd, viewport/property_panel.gd, viewport/palette.gd, viewport/tests/quick/axes.gd

Request:
1. Grid: William: "The sort of fade out of the background grid is nice, but there is a sort of jumpiness to the way it
   comes in as you change your zoom level"; the lines pop in and out of visibility. Find where the pop comes from
   (a level switching from minor to major or the ladder stepping, a fade that isn't continuous across that switch, or
   the fade following the wheel's steps rather than easing) and make every line's opacity change continuously with
   zoom: no frame where a line's alpha jumps. Keep the fade William likes. It's a feel fix (G01): drive the same zoom
   path as his replay and compare.
2. Board history step line: William: "the snaking green line ... should be a bit more gray", "grey with a hint of
   green". The line up to the shown step becomes grey with a hint of green; after it stays grey. The shown step's
   button keeps the one strong green (G20: green is the step a board's Board history shows). A named colour in
   palette.gd, not a literal in the panel.

What can fail:
- A check (headless or quick) that steps the camera distance in small increments across at least two ladder steps and
  finds no grid level's alpha changing by more than a small bound between neighbouring steps; it fails on main.
- quick `axes` still passes (the grid node, the negative axes' gaps).
- The step line's colour is checked against the palette constant, and differs from SHOWN_STEP.

Result line: what caused the pop; the largest per-step alpha change before and after; the step line's new colour.
