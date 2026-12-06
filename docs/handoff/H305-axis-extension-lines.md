### H305 — Axis extension lines: the axes go on past the origin, dotted

Author: Claude (integrator) | Date: 2026-12-06 | Status: answered | For: small

Completes: T246

References: William, 2026-12-06: "can we add the dotted axis extension lines?" with a SketchUp picture: each axis is solid
in its positive direction and dotted, in the same colour, in its negative direction, and both run far out.
W12 (lines are anti-aliased strips of a fixed width on screen; axes 1.75 px), T11.

Today: presenter.gd (around line 435-448) draws the three axes from the origin 2000 mm in the positive direction only;
the grid's lines along the axes stop at the origin so the axes draw over that half.

Reading path: viewport/presenter.gd's grid and axes setup and `_lines`; selection_view.gd's dashes (how a dashed
line is made from segments); W12.

Touches: viewport/presenter.gd, viewport/tests/quick/ (a view or grid section), viewport/CLAUDE.md if it describes
the axes.

Request:
1. Draw each axis's negative half as a dotted line in its axis colour, the same width (W12), from the origin outward.
2. Both halves run far enough that they don't visibly end at normal zoom (match what the grid reaches, or further;
   say what you chose). The grid line under the negative half stays hidden as under the positive one, so the dotted
   axis isn't drawn over a grid line.
3. Nothing snaps to the dotted half that didn't already snap to the axis line.

Checks: quick: the scene has the three dotted negative halves, in red, green and blue, ending where you said. A
screenshot from the default view in the Result shows them. Quick test and gate pass.

Result line: how far the axes run; how the dots look against the grid.

Kind: feature

Response (Gemini, session gemini-spruce-1206-124723):
- Moved the ground grid and axis construction from `viewport/main.gd` into `Presenter.build_grid_and_axes(parent)` in `viewport/presenter.gd` (called from `viewport/main.gd` as `grid_mat = pres.build_grid_and_axes(self)`).
- Each axis now runs `10000.0` mm (`AXIS_EXTENT`, matching `GUIDE_EXTENT`) in both directions: solid in `+X/+Y/+Z` and dotted in `-X/-Y/-Z` using `_dash_segments` from `-dir * 8.0` to `-dir * AXIS_EXTENT` in the same axis colour and `AXIS_LINE_PX = 1.75` width (W12).
- Skipped `i == 0` in the ground grid loop so both positive and negative grid lines along X=0 and Y=0 stay hidden.
- Left `viewport/inference.gd` untouched (`AXIS_LENGTH = 2000.0` positive-only), so nothing snaps to the dotted negative halves.
- Added `viewport/tests/quick/axes.gd` (checks hidden axis grid lines, positive/negative axis colours, widths, 10000 mm extents, and no snap on `-X`, plus default-view screenshot `probes/H305-axis-extension-lines/axes_default.png`).
- `TEST_YOUR_CODE_FAST.sh` (all 33 feature suites + QUICK 636/636 in 45.7 s) and `TEST_BEFORE_MERGING.sh` (`GATE PASS`, QUICK 636/636 in 78.2 s, 365 s total) passed on `4571a2f7`.

Changed from the brief: `viewport/main.gd` (lines 435-448, which the brief described as `presenter.gd`, actually lived in `main.gd`; moved the builder into `viewport/presenter.gd` and replaced the inline block in `main.gd` with `grid_mat = pres.build_grid_and_axes(self)`).

Result: Axes run 10000 mm (10 m) each way from the origin—well past the 2000 mm grid so they don't visibly end at normal zoom—with 12 mm dashes / 8 mm gaps (5 dashes per 100 mm grid square, starting 8 mm from the origin) against a clean background with both X and Y axis grid lines hidden; see `probes/H305-axis-extension-lines/axes_default.png`.
