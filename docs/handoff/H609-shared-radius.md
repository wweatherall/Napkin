### H609 — Share the radius gesture between Circle and Polygon (T382)

Author: cedar | Date: 2026-12-16 | Status: open | For: small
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
