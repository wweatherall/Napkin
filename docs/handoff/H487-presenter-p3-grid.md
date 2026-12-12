### H487 — Window cleanup 4, P3: the grid and axes leave presenter.gd

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered| For: small

Kind: refactor
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: T333 (William: "carry on with the migration"); H480 (`docs/proposals/presenter-split.md`: its row for this job and "What to keep
together"); H457–H459 (3a/3b's method); H264, 1a (order); G01.

Reading path: `docs/proposals/presenter-split.md` (this job's row, "What to keep together") → `viewport/presenter.gd` (the group named) →
`python3 tools/dependency_map.py callers viewport/presenter.gd:<name>`.

Touches: viewport/presenter.gd, viewport/grid.gd (new), viewport/live_preferences.gd, viewport/main.gd

Request:
1. Move group b (grid shader, grid, axes, zoom, gap materials; the static `axis_gap_frac` and `_gap_mat_refs`) into a
   new `viewport/grid.gd`. `live_preferences.gd` (H450) reads the gap setting from its new owner.
2. Move code unchanged; leave a one-line forwarder for each public name that moved.

What can fail:
- The quick gate and the six recorded suites match the claiming commit (Move and Mirror reference differences exist
  already: compare with the claiming commit).
- presenter.gd's public names still work (one-line forwarders; P7 retires them); no behaviour changes.

Result line: lines moved, presenter.gd lines before and after.

**Response (2026-12-11, claude-juniper-1211-185628, claude/h487-presenter-p3-grid, e3f32809):** Group b now lives in `viewport/grid.gd` (194 lines, a child node `pres.grid`, like Guides): shader, grid, axes, zoom, negative-axis gap materials, the statics `axis_gap_frac` / `_gap_mat_refs` / `set_axis_gap_frac`, and the grid's own `_process` recheck. presenter.gd forwards `build_grid_and_axes`, `update_zoom`, `grid_min_px` / `grid_fade_range` (properties) and keeps `AXIS_EXTENT`, `AXIS_LINE_COLORS`, `AXIS_LINE_PX`, `GRID_MIN_PX`, `GRID_FADE_RANGE` as consts pointing at Grid (inference.gd and tests read them). live_preferences.gd reads `Grid.axis_gap_frac` / `Grid.set_axis_gap_frac`; main.gd calls `pres.grid.build_grid_and_axes`. Quick gate green (QUICK 1271 passed; features and worker tests passed). Recorded suites not run.

Changed from the brief: "move code unchanged"; `update_zoom`'s dash-phase lines (`_dash_zoom`, the `_line_mats` loop) stayed in presenter as `set_dash_zoom(dist)` and the grid snap call as `show_grid_step(step)`, both called from grid.gd; those belong to the presenter's line materials and `_Inference`. Moving `_Inference`'s only use out left presenter.gd with an unused static, and Godot 4.6.1 then reports "resources still in use at exit" when the script is checked alone, which the parse gate counts as a failure; keeping `show_grid_step` in presenter fixes it.
Follow-up: P7 retires the grid forwarders and the const aliases.
Result: e3f32809; quick green (1271); 194 lines moved to grid.gd (code and header), presenter.gd 1153 -> 1003.
