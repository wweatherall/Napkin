### H-new-6 — Perpendicular key (Down arrow) and Rotate arrow-key plane locking

Author: gemini | Date: 2026-12-13 | Status: open | For: either
Kind: feature
References: William bundles 2026-12-13 222949, 2026-12-13 223220; G05 (one key per idea).
Touches: viewport/keys.gd, viewport/tools/rotate_tool.gd, viewport/inference.gd, viewport/tests/quick/rotate.gd

Request:
1. In bundle `2026-12-13 222949`, William asks for a perpendicular inference/lock key and asks whether `Down` arrow does anything yet (`KEY_DOWN` is currently unused in all drawing/push/move/rotate tools). Add perpendicular inference/locking on `KEY_DOWN` where applicable (e.g. line/guide/push/to_point).
2. In bundle `2026-12-13 223220`, William notes that arrow keys (`Up`/`Left`/`Right`) should lock the rotation plane in `viewport/tools/rotate_tool.gd` before the first point is clicked.
3. Add tests in `viewport/tests/quick/rotate.gd` (and inference/tool tests for `KEY_DOWN`).

Checks: `tools/TEST_YOUR_CODE_FAST.sh`.
