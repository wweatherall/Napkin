# H400 wall-mount lag results (`wall mount.FCStd` copy: `b5_ca0bf0c18b2a0211d3f3a507f00f31a8`, 6,762 tris, 50 verts, 221 edges)

25 mouse-move frames per scenario at 1280x800 (matching feedback `2026-12-08 210547` where William was moving and axis-locking in Move).

| Scenario | Before avg / max (ms) | After avg / max (ms) | Before `tool_move` / `view.preview` (ms) | After `tool_move` / `view.preview` (ms) |
|---|---|---|---|---|
| `select_hover` | 10.27 / 10.76 | 1.94 / 5.81 | 8.30 / 8.11 (n=25) | 0.29 / 3.74 (n=1) |
| `select_box_drag` | 1.56 / 1.61 | 1.57 / 1.71 | — | — |
| `push_hover` | 2.06 / 2.71 | 2.09 / 2.75 | 0.46 / 0.02 | 0.49 / 0.02 |
| `push_drag` | 6.34 / 87.94 | 5.84 / 84.81 | 1.22 (`infer.point` 0.98, `curved_segs` 0.72) | 0.78 (`infer.point` 0.53, `curved_segs` 0.05 / 0.002 cached) |
| `move_hover` | 10.41 / 11.02 | 2.45 / 13.85 | 8.47 / 8.37 (n=25) | 0.25 / 3.35 (n=1) |
| `move_drag_free` | 99.22 / 101.72 | 7.22 / 13.92 | 95.28 / 19.56 (~75 ms in `Geo.feature_edges`) | 4.68 / 3.58 |
| `move_drag_axis_lock` | 101.83 / 110.57 | 6.48 / 6.88 | 97.91 / 20.08 (~77 ms in `Geo.feature_edges`) | 4.49 / 3.42 |
