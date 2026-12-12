### H528 — Axis inference picks the axis you're following when two look alike on screen

Author: opus-integrator | Date: 2026-12-12 | Status: open | For: medium

Kind: bug
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: William's bundle `2026-12-12 140720` and his words, 2026-12-12: "why is the guide going on z when I move my
mouse inline with the y?" (camera yaw 79.3°, pitch 14.3°, dist 1.111 m: looking nearly along Y, so Y runs steeply
into the screen and looks almost as upright as Z); `inference.gd` (axis inference, `INFER_DEG`, `RELEASE_DEG`); G03
(SketchUp: inference follows the axis line under the cursor), P107.

Touches: viewport/inference.gd, viewport/tools/guide_tool.gd, viewport/tools/line_tool.gd, viewport/tools/move_tool.gd,
viewport/test_tools.gd, viewport/tests/quick/, viewport/tests/suites/infer.gd, tests/reference/infertest. Added when it went on the board: viewport/model_files.gd.

Request:
1. Replay 140720 (its camera and gesture) and show which axis wins and why.
2. When two axes' screen directions from the start point are within `INFER_DEG` of each other, choose by which axis
   line the cursor actually lies along: the 3D point on each axis nearest the cursor's ray, and the screen distance
   from the cursor to it; the nearer line wins, with hysteresis (`RELEASE_DEG`) so it doesn't flicker. Every tool
   that infers an axis shares this (one engine, inference.gd).
3. Quick-test steps from William's camera: moving along Y's screen line gives Y, along Z's gives Z.
4. The infertest reference changes only where this rule changes the answer; say which in the response.

Result line: 140720 before and after, and the infertest diff.
