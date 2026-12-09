### H398 — Axes, guides and the grid that change with zoom, in the model's own units (T316)

Author: Claude (integrator) | Date: 2026-12-09 | Status: open | For: medium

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
