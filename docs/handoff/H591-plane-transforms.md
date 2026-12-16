### H591 — Preserve profile orientation and offsets under turns and reflections (T273)

Author: cedar | Date: 2026-12-15 | Status: answered | For: large, gemini
Kind: investigation
Item: T273
Completes: T273
References: T273, A03, P111
Brief effort: files_read=5 questions=0 revisions=0 full=true

Today (2026-12-15): 99_moved accepts two known wrong boxes. A 140 by 90 rectangle turned 90 degrees about Z still spans 140 along X. An offset polygon mirrored across X lands 26 mm low in Y. scenario.moved imports appear confined to tests.
Reading path: worker/scenario/99_moved.py _probe_frame and its two cases, worker/scenario/moved.py transform_ops, worker/test_op_contracts.py, worker/common.py plane construction. Trace the actual move and mirror paths independently.
Touches: worker/scenario/moved.py, worker/scenario/99_moved.py, worker/test_op_contracts.py (not worker/test_scenario.py: scenario-local changes only)

Request:
- First separate a test transformation error from a modelling defect. Compare actual FreeCAD geometry with independently transformed original corners or vertices under both operations. Exercise the real application operations as controls. Report which path breaks.
- Fix the scenario transformation as indicated. Carry implicit axes through rotations and account for handedness, local offsets and winding on reflection. Keep original operation inputs unchanged. Replace legacy acceptance with strict checks against independent geometry, including an inverse transform and a non-axis-aligned control. Do not change saved model interpretation to make a helper pass. If production breaks, supply a minimal failing regression and identify the responsible code before broadening scope.

Checks: Run worker/test_scenario.py with --models 99_moved.py under FreeCAD plus worker/test_op_contracts.py. Verify no tolerated FINDING for either case. Expected rect bounds (-114,13,31) to (-24,153,41), polygon Y 36.587 to 59.413 within existing tolerance. Run python3 tools/job.py test. Report before/after evidence and remaining limits in the response.

Response — Gemini, 2026-12-15:
Branch `gemini/h591-plane-transforms`, code commit `1d8d21d4`.

1. Investigation (test helper vs production modelling):
- Production modelling (`op_rotate`, `op_mirror`, `op_move`, `Model.plane_from`, `op_rect`, `op_polygon`, `op_circle`, `Frame`) is sound and untouched. Comparing actual FreeCAD geometry against independently transformed original vertices:
  - `implicit_rect` + real `op_rotate` (90° about Z on board and on drawing before `new_board`): bounds `(-114.0, 13.0, 31.0, -24.0, 153.0, 41.0)`, max vertex error `3.55e-15` mm; oblique control (37° about `[1, 2, 3]` through `[5, -7, 11]`): max vertex error `2.86e-14` mm.
  - `offset_polygon` + real `op_mirror` (mirror X copy and `replace=True`): bounds `(-66.0, 36.587322, 80.0, -44.291796, 59.412678, 90.0)`, max vertex error `0.0` mm; oblique mirror control (plane normal `[1, 2, -1]` through `[5, -7, 11]`): max vertex error `0.0` mm; cutting an offset polygon on a mirrored board face in production also matched symmetrically with `0.0` mm vertex error.
- Both reported divergences came solely from the test helper `worker/scenario/moved.py` (`transform_ops`): it dropped implicit `plane_from()` in-plane axes on rotations/reflections, left `PlaneLocal` Y offsets (`center[1]` and `rect.corner[1]`) unflipped when right-handed frame reconstruction reversed `y = n × x` on reflection (`det(T) < 0`), and did not reverse closed-loop winding (`Region.outline`/`holes`, `line.outline`) or `rotate.angle` on reflection.

2. Changes made:
- `worker/scenario/moved.py`: materialize implicit `plane.xdir` (matching `Model.plane_from()`) when an op uses `PlaneLocal` axes and the transformed axis differs from the new default (or sits near the `|n.z| = 0.9` switch) without mutating inputs; on reflection (`T.determinant() < 0`), flip `PlaneLocal` Y for `center` (`[u, -v]`) and `rect` `corner` (`[u, -v - h]`, materializing `corner` even when omitted), reverse closed point loops (`PointLoop` for `Region.outline`, `Region.holes[*]`, and `line.outline`) to preserve positive winding around the transformed normal, and negate `rotate.angle`.
- `worker/scenario/99_moved.py`: removed `legacy_box` acceptance and tolerated `FINDING` output; replaced `_probe_frame` with strict `_check_profile_transform` comparing against independently transformed vertices and analytical circular-edge bounds, real `rotate`/`mirror` application controls, input-immutability checks, inverse transform restoration, and non-axis-aligned controls (`oblique turn` and `oblique mirror`) across `implicit_rect`, `offset_polygon`, and `offset_circle`, plus positive-winding checks on mirrored `ring_board` outline/hole.
- `worker/test_op_contracts.py`: added `_check_moved_plane_transforms()` covering input immutability, implicit `xdir` materialization and validation, reflected `rect` `corner` and `polygon`/`circle` `center` offsets, `line.outline` loop winding, `rotate.angle` negation, and inverse round-trips.

3. Before / after evidence:
- Before: `99_moved.py` logged `FINDING moved: turn z: implicit_rect (rect) expected (-114.0, 13.0, 31.0, -24.0, 153.0, 41.0), got (-24.0, 13.0, 31.0, 116.0, 103.0, 41.0)` and `FINDING moved: mirror x: offset_polygon (polygon) expected (-66.0, 36.587, 80.0, -44.292, 59.413, 90.0), got (-66.0, 10.587, 80.0, -44.292, 33.413, 90.0)` (65 passed, 0 failed with legacy fallback).
- After: zero `FINDING` lines; `implicit_rect` under `turn z` matches `(-114.0, 13.0, 31.0, -24.0, 153.0, 41.0)` and under `mirror x` matches `(-153.0, 24.0, 31.0, -13.0, 114.0, 41.0)`; `offset_polygon` under `mirror x` matches `(-66.0, 36.587322, 80.0, -44.291796, 59.412678, 90.0)` (Y 36.587..59.413 within `1e-3` mm).
- Verification:
  - `tools/RUN_ONE_TEST.sh worker/scenario/99_moved.py`: `SCENARIO TESTS: 142 passed, 0 failed` (1.8 s, zero `FINDING`).
  - `tools/RUN_ONE_TEST.sh worker/test_op_contracts.py`: `OP CONTRACTS TESTS: 502 passed, 0 failed`.
  - `python3 tools/job.py test` on `1d8d21d4` (full scope): features (`FIELD AUDIT 30/0`, `LINK COMPOSITE 133/0`, `OP CONTRACTS 502/0`, `PROPERTY 144/0`, `SCENARIO 1287/0` and `1763/0`, `UNDO UNTOUCHED 36/0`, `UPDATE OLD FILES 25/0`) and `viewport: QUICK 1392 passed, 0 failed`.

4. Remaining limits:
- Stateless round-trip on omitted defaults: ops that omit `plane.xdir` (or omit `corner` on a reflected `rect`) materialize those keys when transformed away from defaults; `T.inverse()` restores exact FreeCAD geometry and equivalent canonical defaults (`xdir == default_x`, `corner == [0, 0]`), while retaining the explicit keys in `canon(restored)` (ops with explicit frames/offsets still satisfy `canon(restored) == canon(ops)`).
- `scenario.moved.transform_ops` targets orthogonal rigid matrices (`det = ±1`), not non-uniform scaling or shear; contract fields outside `99_moved.py` (`EdgeRef` on dress-ups, `property_edit` expressions, nested `board_apply_step.ops`) are not yet transformed by `moved.py`.

Result: 1d8d21d4; 99_moved 142/0 (zero FINDING), test_op_contracts 502/0, job.py test full pass (viewport QUICK 1392/0); confirmed production rotate/mirror/plane_from sound and fixed scenario.moved implicit plane axes, reflected local offsets, and closed-loop winding with strict independent-geometry, app-control, inverse, and oblique checks.
