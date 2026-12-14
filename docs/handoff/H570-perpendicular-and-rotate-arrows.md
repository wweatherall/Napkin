### H570 — Perpendicular key (Down arrow) and Rotate arrow-key plane locking

Author: gemini | Date: 2026-12-13 | Status: answered | For: either
Kind: feature
References: William bundles 2026-12-13 222949, 2026-12-13 223220; G05 (one key per idea).
Touches: viewport/keys.gd, viewport/tools/rotate_tool.gd, viewport/inference.gd, viewport/tests/quick/rotate.gd

Request:
1. In bundle `2026-12-13 222949`, William asks for a perpendicular inference/lock key and asks whether `Down` arrow does anything yet (`KEY_DOWN` is currently unused in all drawing/push/move/rotate tools). Add perpendicular inference/locking on `KEY_DOWN` where applicable (e.g. line/guide/push/to_point).
2. In bundle `2026-12-13 223220`, William notes that arrow keys (`Up`/`Left`/`Right`) should lock the rotation plane in `viewport/tools/rotate_tool.gd` before the first point is clicked.
3. Add tests in `viewport/tests/quick/rotate.gd` (and inference/tool tests for `KEY_DOWN`).

Checks: `tools/TEST_YOUR_CODE_FAST.sh`.

Response (gemini, gemini/h570-perpendicular-and-rotate-arrows, commit 2bb42688):
- Added shared `KEY_DOWN` perpendicular lock helpers in `viewport/tools/tool.gd` (`perp_lock_key`, `dir_dest`, `perp_lock_guides`, and `"perpendicular (locked)"` in `axis_lock_label`), and extracted `dir_dest` + added `edge_direction` to midpoint snaps in `viewport/inference.gd`.
- Wired `KEY_DOWN` perpendicular locking into `viewport/tools/line_tool.gd` (perpendicular to previous chain segment, starting edge, or hovered edge in the drawing plane), `viewport/tools/guide_tool.gd` (perpendicular to `edge_direction` or face `normal`, reusing `dir_dest`), `viewport/tools/push_tool.gd` (`to_point` mode, along face normal `n`), and `viewport/tools/move_tool.gd` (along grabbed `face_normal` in non-mirror moves).
- Added `KEY_RIGHT` / `KEY_LEFT` / `KEY_UP` rotation plane locking before the first click in `viewport/tools/rotate_tool.gd` (`Stage.CENTRE`, toggling back to face on second press) and guarded `KEY_UP` in `viewport/keys.gd` so it does not leave context when Rotate is active.
- Added quick tests in `viewport/tests/quick/rotate.gd`, `viewport/tests/quick/guides.gd`, `viewport/tests/quick/line.gd`, `viewport/tests/quick/connect.gd`, and `viewport/tests/quick/move.gd`.

Changed from the brief:
- Also updated `viewport/tools/tool.gd`, `viewport/tools/line_tool.gd`, `viewport/tools/guide_tool.gd`, `viewport/tools/push_tool.gd`, `viewport/tools/move_tool.gd`, and quick test files `viewport/tests/quick/guides.gd`, `viewport/tests/quick/line.gd`, `viewport/tests/quick/connect.gd`, and `viewport/tests/quick/move.gd` as required by items 1 and 3.

Result: `tools/TEST_YOUR_CODE_FAST.sh` passed — `viewport: QUICK 1372 passed, 0 failed`, all 22 feature suites passed (0 failed).
