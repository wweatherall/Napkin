### H398 — Axes, guides and the grid that change with zoom, in the model's own units (T316)

Author: Claude (integrator) | Date: 2026-12-09 | Status: answered | For: medium

Item: T316
Completes: T316
Kind: feature (an attempt; William: "easy enough to fix afterwards ... can be adjusted later")
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: William's feedback `2026-12-08 205949` (lines made of clusters of finer lines that become one line of a
larger pattern as you zoom out, like a fractal). William, 2026-12-09: it's about the axes and helper (guide) lines;
explore and attempt it. Side car: grid lines on large units of the model's own units when zoomed out and smaller ones
as you zoom in: yards, feet, inches, eighths, hundredths, thousandths; metres, decimetres, centimetres, millimetres.
Today: viewport/presenter.gd `build_grid_and_axes` (~375, fixed `GRID_EXTENT` 2000 mm, fixed spacing), the dashed
axis/guide lines (`draw_dashed`, line.gdshader / line.gdshaderinc), units from units.gd (the model's units), the grid
snap `Inference.GRID` (10 mm).

Touches: viewport/presenter.gd, viewport/line.gdshader, viewport/line.gdshaderinc, viewport/camera_rig.gd,
viewport/units.gd, viewport/tests/quick/axes.gd

Request:
1. **Grid**: pick the spacing from the camera distance and the model's units, from the ladder above (imperial:
   yd, ft, in, 1/8 in, 0.01 in, 0.001 in; metric: m, dm, cm, mm, and below), so lines are never closer than about
   8 px on screen; the next level down fades in as you zoom in (major lines stronger, minor fainter), no popping.
   Ideally in the shader (one mesh, no rebuild per zoom).
2. **Axes and guide lines**: the dashes follow the same idea: dash length in screen terms at any zoom, grouping into
   the larger pattern when zoomed out. Make an attempt; say in the response what you tried and how it looks.
3. Keep G07: the red/green/blue axis colours and the grey guide colour unchanged. Snapping is not part of this job
   (the grid snap stays as it is; say if it should follow the visible grid later).
4. Tunables for the minimum on-screen spacing and fade range.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`; `--shots` at three zoom levels in mm and in inches, light and dark, named in
the response.

Response (Gemini, `gemini/h398-zoom-aware-lines`, commit `6abc0216`):
1. **Zoom- and unit-aware ground grid** (`viewport/units.gd`, `viewport/presenter.gd`, `viewport/camera_rig.gd`):
   - Added `GRID_LADDER_METRIC` (`0.01 mm`..`10 m`), `GRID_LADDER_IMPERIAL` (`0.001 in`, `0.01 in`, `1/8 in`, `1 in`, `1 ft`, `1 yd`, `10 yd`), and `Units.grid_levels()` to pick `minor_mm`, `major_mm`, and smoothstep `minor_fade` from `mm_per_px`, `grid_min_px` (default `8.0`), and `grid_fade_range` (default `2.5`).
   - Replaced the static `line_mesh` grid in `Presenter.build_grid_and_axes()` with a single `PlaneMesh` (`500 m × 500 m`) and `GRID_SHADER_CODE` (`render_priority = -10`). The fragment shader computes anti-aliased `minor` and `major` lines via `fwidth(pos_mm)`, masks out `X=0` and `Y=0` so axes draw cleanly on top, attenuates grazing angles near Nyquist, and blends `major` alpha from `minor_alpha` to `major_alpha` as `minor_fade` rises so stepping levels never pops.
   - Added live tunables `grid_min_px` (`GRID_MIN_PX = 8.0`) and `grid_fade_range` (`GRID_FADE_RANGE = 2.5`) on `Presenter`, and updated `Presenter.update_zoom()` from `CameraRig.update_camera()` (and `Presenter._process()` when `current_units()` or viewport height changes).
2. **Fractal dashed axes and guide lines** (`viewport/line.gdshader`, `viewport/line.gdshaderinc`):
   - Added `fractal_dash_coverage()` in `line.gdshaderinc` driven by `dash_zoom = log4(dist)`. Three hierarchical screen-pixel periods (`P0`, `P1 = 4*P0`, `P2 = 16*P0`) shift continuously across `fract(dash_zoom)`: at `t = 0`, `8 px` dashes with `12 px` gaps form clusters of 3 dashes (`cluster_duty = 0.65`); as you zoom out (`t -> 1`), the fine gaps fill in while the cluster period shrinks to `20 px` (`8 px` on, `12 px` off) and the next level opens up.
   - Visually, negative axes (`AxisNegX/Y/Z`) and construction guides (`ConstructionGuides`) read as clusters of fine dashes that smoothly merge into single dashes of the coarser pattern as you zoom out, while keeping dash sizes in screen-pixel terms at every zoom and keeping G07 colours unchanged.
3. **Grid snap**: Left `Inference.GRID` unchanged as requested. Follow-up: grid snap could optionally read `Units.grid_levels(...)["minor_mm"]` (or a toggle) in a later job so snapping matches the visible minor grid.
4. **Tests & screenshots**: Updated `viewport/tests/quick/axes.gd` to verify the single `PlaneMesh` grid, axis-hiding shader, metric/imperial ladders across 3 zoom levels (`close` `0.15 m`, `default` `2.0 m`, `far` `25.0 m`), `dash_zoom` progression, and `grid_min_px` tunable.
   - Light shots (`scratch/h398-shots-light/vp2/`): `axes_mm_close.png`, `axes_mm_default.png`, `axes_mm_far.png`, `axes_in_close.png`, `axes_in_default.png`, `axes_in_far.png`.
   - Dark shots (`scratch/h398-shots-dark/vp2/`): `axes_mm_close.png`, `axes_mm_default.png`, `axes_mm_far.png`, `axes_in_close.png`, `axes_in_default.png`, `axes_in_far.png`.

Changed from the brief:
- `viewport/main.gd` (outside Touches, mechanical call-site update P73): wired `camera_rig.grid_mat = grid_mat` and `camera_rig.pres = pres` right after `build_grid_and_axes(self)` to remove the `m.grid_mat` reach-through in `viewport/camera_rig.gd`, and added `current_units()` so `presenter.gd` can read the model's units without `m.measure.units`.

Result: `tools/TEST_YOUR_CODE_FAST.sh` passed on `6abc0216` (parse 9 s; `QUICK 938 passed, 0 failed` in 27.3 s; all 37 feature suites passed, 0 failed).
