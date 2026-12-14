### H573 — Fix pull preview on boards with roundovers

Author: gemini | Date: 2026-12-13 | Status: answered | For: either
Kind: bug
References: William bundles 2026-12-13 223551, 2026-12-13 223608.
Touches: viewport/tools/push_tool.gd, viewport/drafts.gd, viewport/tests/quick/push.gd

Request:
In bundles `2026-12-13 223551` and `2026-12-13 223608`, William reports: "roundovers look wrong on the pull preview" when using `push (separate)` on a model with filleted/rounded boards.
1. Reproduce the pull preview distortion on a rounded board (e.g. from `2026-12-13 223608/ops.json`) in `viewport/tools/push_tool.gd` / `viewport/drafts.gd` and fix how the preview mesh/extrusion handles filleted faces.
2. Add a regression test in `viewport/tests/quick/push.gd`.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`.

Response:
Pulling a face whose edges are rounded moved the rounding strips up with the face (H394) but left out the side wall that grows under them, so the draft showed a gap where the wall should continue. `_fillet_follow_tris` (viewport/tools/push_tool.gd) now adds that wall quad for each rounded edge lying on the pushed face. I could not run the app by eye: I reproduced the gap numerically (new quick step `_rounded_top_pull_wall` in push.gd fails without the fix: 1 failed, passes with it). Not done: the draft's prism still has inner walls at the inset of the flat face, which sit inside the true volume; and vertical-edge roundings were left as they were. Unsure this is all William saw in the screenshot (a rotated copy with a loft), so it needs his eye.
Origin: H394 — `_fillet_follow_tris` was added there with strips only (git log -S _fillet_follow_tris: 45fe91a2), no wall under the moved rounding. Cause: coder.
Changed from the brief: none.
Result: quick green (1364); the new step fails on the old code.
Status: answered
