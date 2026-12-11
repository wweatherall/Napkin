# T-new-1 — Axis lines break up close in: with the origin behind the camera, the +Y axis draws as a...

Status: Open | Covers: viewport/presenter.gd, viewport/line.gdshaderinc

Axis lines break up close in: with the origin behind the camera, the +Y axis draws as a broken hair-line or not at all, and the grid hides its own line there, so a grid line looks missing (William 2026-12-10 223417)

Result / next step: Reproduced by H432 (camera target (0.1,0,-0.95) m, dist 0.35, yaw -38, pitch -26: no axis; dist 1.0, pitch -30: hair-line). LINE_NEAR 0.006 -> 0.05 doesn't fix it. Fix the strip in line_position (clip to the view, not just the near plane); or let the grid draw its line under the axes (needs William: negative axes' gaps would show grey).
