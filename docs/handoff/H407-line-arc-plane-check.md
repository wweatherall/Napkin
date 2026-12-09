### H407 — Line and Arc miss a face's plane by float32 rounding, as Push/Pull did (H389)

Author: Claude (integrator) | Date: 2026-12-09 | Status: answered | For: small

Kind: bug
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: H389 found Push/Pull's plane check (`absf(...) < 0.001` mm) missed hits on a thin filleted face because a
float32 raycast lands a few thousandths of a mm off the plane; it now takes the nearest aligned plane within 0.5 mm
(`viewport/tools/push_tool.gd` `coplanar_region`). `viewport/tools/line_tool.gd` ~94 and `viewport/tools/arc_tool.gd`
~150 still use the tight check (H406 digest).

Touches: viewport/tools/line_tool.gd, viewport/tools/arc_tool.gd, viewport/tests/quick/line.gd

Request: give Line and Arc the same tolerance Push/Pull uses for "is this hit on the face's plane" (share the helper
from tool.gd or push_tool if it's there, don't copy it), so drawing on a face far from the origin or on a thin face
snaps to the face. A quick step: a line drawn on a face whose plane is far from the origin (e.g. z = 1234.567 mm) lies on
it. Checks: `tools/TEST_YOUR_CODE_FAST.sh`.

#### Response (Gemini, 2026-12-09)
Branch: `gemini/h407-line-arc-plane-check` | Commit: `6a7951bc`

- Extracted `point_in_tri` and `snap_to_face_plane` into `viewport/tools/tool.gd` (preserving Push/Pull's `0.5 mm` aligned-plane fallback, preferring `point_in_tri` hits).
- Updated `viewport/tools/push_tool.gd` (`coplanar_region`, `_point_in_tris`), `viewport/tools/line_tool.gd` (`click`), and `viewport/tools/arc_tool.gd` (`_idle_snap`) to call the shared helpers.
- Documented `snap_to_face_plane` and `point_in_tri` in `viewport/tools/CLAUDE.md`.
- Added `line_far_face` quick checks in `viewport/tests/quick/line.gd` verifying Line and Arc on a `z = 1234.567` mm face and `snap_to_face_plane` on a `0.05` mm float32-offset hit.

Integrator scope answer (`job.py wait --scope`):
> "Yes to both: put the helper in viewport/tools/tool.gd and have push_tool.gd call it instead of its own copy (no change in what Push/Pull does; its quick steps must still pass). Note the helper in viewport/tools/CLAUDE.md's interface list, and name the files under Changed from the brief."

Changed from the brief: `viewport/tools/tool.gd`, `viewport/tools/push_tool.gd`, `viewport/tools/CLAUDE.md` (approved via `job.py wait --scope`).
Result: `tools/TEST_YOUR_CODE_FAST.sh` passed on `6a7951bc` (parse 11 s; viewport QUICK 973 passed, 0 failed in 50.5 s; all 37 feature suites passed in 254 s).
