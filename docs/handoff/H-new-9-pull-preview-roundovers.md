### H-new-9 — Fix pull preview on boards with roundovers

Author: gemini | Date: 2026-12-13 | Status: open | For: either
Kind: bug
References: William bundles 2026-12-13 223551, 2026-12-13 223608.
Touches: viewport/tools/push_tool.gd, viewport/drafts.gd, viewport/tests/quick/push.gd

Request:
In bundles `2026-12-13 223551` and `2026-12-13 223608`, William reports: "roundovers look wrong on the pull preview" when using `push (separate)` on a model with filleted/rounded boards.
1. Reproduce the pull preview distortion on a rounded board (e.g. from `2026-12-13 223608/ops.json`) in `viewport/tools/push_tool.gd` / `viewport/drafts.gd` and fix how the preview mesh/extrusion handles filleted faces.
2. Add a regression test in `viewport/tests/quick/push.gd`.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`.
