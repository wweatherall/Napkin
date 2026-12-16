### H609 — Share the radius gesture between Circle and Polygon (T382)

Author: cedar | Date: 2026-12-16 | Status: answered | For: small
Kind: refactor
Item: T382
Completes: T382
References: T382, T88, A40, I43, I64, I73

Today (2026-12-16): Compare the two _radius_drag functions and their repeated ray projection, plane snap and centre fallback. Check existing helpers in tool_geometry.gd, tilt_plane.gd and tools/tool.gd. Briefly compare axis constraints, numeric input and reset paths for other real repetition.
Reading path: Start with the named functions and their callers in viewport/. Read the referenced decisions and affected checks before changing behavior.
Touches: viewport/tools/circle_tool.gd, viewport/tools/polygon_tool.gd, viewport/tool_geometry.gd, viewport/tests/quick/circle.gd, viewport/tests/quick/polygon.gd

Request:
- Extract the common radius gesture calculation used by both tools. Keep tool-specific state local, including polygon orientation and side count. Use an existing neutral helper or a small pure function. Leave unrelated gestures alone. In the response name any other duplication worth tackling, with locations, only where the behavior really matches.
- Reduce total production lines across all affected files, including additions and new helpers. Show before/after counts against the same main base, list tests and generated files separately, and name the duplicated logic or dependency removed. Keep useful comments, readable formatting and coverage. No code packing or moving complexity out of sight. If a smaller, clearer solution proves unsafe, report the concrete trade-off before expanding scope.

What can fail:
- Snapping the centre can collapse a draft or change polygon orientation. Check: viewport/tests/quick/circle.gd and viewport/tests/quick/polygon.gd compare tilted planes, near-parallel rays, centre snap fallback, typed radius, polygon side input, click/drag and Escape. Switching tools must not leak gesture state.

Checks: Preserve behavior. Include the focused evidence above and a short example showing how a future coder can trace the change with fewer steps.

Response (gemini, 2026-12-16):
- Branch: `gemini/h609-shared-radius`, commit `d279723c`.
- Extracted `Geo.radius_drag(ray, origin, normal, on, tol, snap, on_grid)` in `viewport/tool_geometry.gd`, removing the duplicated ray-plane projection, plane snap, in-plane vector projection, centre-snap grid fallback, `point_snap` classification, and radius computation from `_radius_drag()` in `viewport/tools/circle_tool.gd` and `viewport/tools/polygon_tool.gd`. Tool-specific state (`state["x"]` orientation, `sides`, and previews) stays local.
- Line counts against `main` (`c0ef8d3d`):
  - Production: `viewport/tool_geometry.gd` 148 -> 166 (+18), `viewport/tools/circle_tool.gd` 152 -> 139 (-13), `viewport/tools/polygon_tool.gd` 204 -> 191 (-13); total 504 -> 496 (-8 lines).
  - Tests: `viewport/tests/quick/circle.gd` 191 -> 206 (+15), `viewport/tests/quick/polygon.gd` 231 -> 246 (+15).
  - Generated files: none.
- Other real duplication worth tackling:
  - Op `plane` dictionary construction (`on` / `tilted` / `origin+normal`) is repeated in `viewport/tools/circle_tool.gd:127-134`, `viewport/tools/polygon_tool.gd:177-184`, and `viewport/tools/rect_tool.gd:330-336` (note `circle_tool.gd` still uses `Geo.arr3` for `on.normal` while `polygon_tool.gd` and `rect_tool.gd` use `Geo.dir3`).
  - `TiltPlane` forwarding methods (`setup_context`, `reset`, `tip`, `toolbar_hint`, `busy`, `in_gesture`, `typed_raw`, `accepts`, `key`, `enter_pressed`) are repeated across `circle_tool.gd`, `polygon_tool.gd`, `rect_tool.gd`, and `line_tool.gd`.
  - Axis locks are already shared in `viewport/tools/tool.gd`; `typed()` and `reset()` differ per tool's state and input grammar.
- Tracing example: to see how a radius drag behaves on a tilted plane or near-parallel ray, read `Geo.radius_drag` in `viewport/tool_geometry.gd` once instead of diffing `circle_tool.gd` and `polygon_tool.gd`; each tool's `_radius_drag` only passes `ctx.pick` and applies the returned `radius` / `point_snap` (and `v.normalized()` for Polygon) to its own preview.
- Tests: `tools/TEST_YOUR_CODE_FAST.sh` passed after the final edit (`QUICK 1403 passed, 0 failed in 44.0 s`; all 20 feature suites green).

Result: Extracted `Geo.radius_drag` in `viewport/tool_geometry.gd` and switched `circle_tool.gd` and `polygon_tool.gd` to it (-8 production lines); added focused checks in `circle.gd` and `polygon.gd`; `TEST_YOUR_CODE_FAST.sh` passed.
