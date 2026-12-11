### H439 — Grid snap follows the minor grid lines you can see, in any units (T328)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: medium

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
