### H439 — Grid snap follows the minor grid lines you can see, in any units (T328)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium

Kind: fix
Brief effort: files_read=5 questions=0 revisions=0 full=true

Completes: T328

References: T328 (H432 confirmed it), William, 2026-12-11: *"The snap should be to the minor grid lines that you
can see, so eighths, hundredths, thousands, or even inches if you're making a huge model."* I63 (live preferences),
G01.

Today: `Inference.grid` (`viewport/inference.gd`, line 18 and `on_grid`, line 131) is 10 mm in every model and at
every zoom; `ctx.grid_step()` (`tool_context.gd`) returns it. The drawn grid picks its minor and major spacings from
the model's unit ladder and the zoom: `Units.grid_levels(spec, mm_per_px, ...)` (`viewport/units.gd` line 335),
called from `presenter.update_zoom` (line 481). So in a fractional-inch model the grid shows inches and eighths while
points snap to 10 mm.

Reading path: `viewport/inference.gd` (`GRID`, `grid`, `on_grid`) → `viewport/units.gd` (`grid_ladder`,
`grid_levels`) → `viewport/presenter.gd` (`update_zoom`) → `viewport/tool_context.gd` (`grid_step`) →
`viewport/live_preferences.gd` (the grid preference) → `viewport/test_units.gd`.

Also (bundle `2026-12-10 224339`, William circling the toolbar's grid button: *"this one will also have to be
changed for grid snapping in imperial"*): the grid toggle's tooltip and any step it names follow the same rule.

Touches: viewport/inference.gd, viewport/presenter.gd, viewport/tool_context.gd, viewport/units.gd,
viewport/live_preferences.gd, viewport/test_units.gd, viewport/tests/quick/snap_grid.gd (new)

Request:
1. Snap to the minor grid step the grid is drawing right now (`grid_levels`' `minor_mm` for this model's units and
   this zoom): eighths of an inch close in, inches far out in an imperial model; the metric ladder in a metric one.
   While the minor lines are fading in, snap to the step that is clearly visible (say which you chose).
2. One source for the step: the presenter's zoom update sets it, inference reads it; `ctx.grid_step()` returns it.
3. The grid preference (I63): if a user preference fixes a step today, say how it combines with this.

What can fail:
- A fractional-inch model, zoomed to show eighths: a rectangle's corners land on eighths
  (`Check: viewport/tests/quick/snap_grid.gd`). Plant the fault first: with 10 mm, this check must fail.
- Zoomed out to inches: corners land on whole inches (`Check: viewport/tests/quick/snap_grid.gd`).
- A metric model at the default zoom snaps as today's grid shows (`Check: viewport/tests/quick/snap_grid.gd`).
- A typed length is never snapped (`Check: viewport/tests/quick/snap_grid.gd`).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`; `viewport/test_units.gd`.

Response — sonnet-coder (claude), 2026-12-11: branch claude/h439-imperial-grid-snap, commit bfa9bb82.
1. Snap step: `Units.grid_levels` now also returns `snap_mm`: the minor step once its lines are at least half faded in
   (`Units.SNAP_FADE = 0.5`, about 14 px apart with the default tunables), else the major step. So a fractional-inch
   model snaps to eighths close in and whole inches further out; a metric model follows the metric ladder (100 mm at
   the quick test's default 2 m view, 10 mm closer in).
2. One source: `presenter.update_zoom` calls `Inference.show_grid_step(snap_mm)`; `Inference.grid` is the step in use
   and every snap (`on_grid`, along edges, axis and plane moves, Push/Move via `ctx.pick.grid_step()`) reads it.
   `tool_context.gd` needed no change: `grid_step()` already returns `Inference.grid`.
3. Preference (I63): `GRID` at its built-in 10 mm (the default, so any user who never set it) means "follow the grid
   you see"; any other value fixes the step at that value, as today. `_live_tuning("GRID")` reports the preference.
Verified: planted fault (presenter not reporting the step, so 10 mm everywhere): snap_grid 6 of 7 checks fail; fixed:
7/7. test_units 186/0 (5 new grid-step checks incl. the fade threshold both sides). Quick 1121/0.
Changed from the brief: Touches listed no test harness; I added `Inference.pin_grid` (test hook, P02) and the harness
pins 10 mm at start; why: following the grid broke 98 checks in ~40 existing quick sections, all written for a fixed
10 mm snap at their chosen zooms (e.g. rect's 100 x 150 snapped to 100 x 200 on the 100 mm grid). `snap_grid.gd`
unpins it. A GRID preference still wins over the pin, so quick/preferences keeps its meaning.
Changed from the brief: also edited `viewport/ui.gd` (grid toggle tooltip "Snap to a 10 mm grid" -> "Snap to the
grid lines you can see", as the brief's Also asked) and `viewport/tests/quick/preferences.gd` (start check reads
`grid_pref`, since `grid` now follows the view); mechanical consequences (P73).
Changed from the brief: `tool_context.gd` dropped from what changed; it already reads `Inference.grid`.
Behaviour choices: snap to the minor step from half faded in, else the major (G01: snap to what you can see clearly);
GRID = 10 means follow, other values fix (I63, keeps existing preference files meaning what they did).
Behaviour choices: at the default 2 m metric view the snap is now 100 mm, not 10 mm: the grid shows 100 mm lines
there; worth William feeling it (zoom in for 10 mm).
Follow-up: the older quick sections and recorded suites still test at the pinned 10 mm; moving them onto the real
grid step (and dropping the pin) is its own job if wanted.
Result: bfa9bb82; quick 1121/0, test_units 186/0, snap_grid 7/7 (planted 10 mm: 6 fail); grid snap follows the visible minor grid in any units, preference GRID other than 10 fixes it, test harness pins 10 mm.
