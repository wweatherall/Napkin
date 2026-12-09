### H407 — Line and Arc miss a face's plane by float32 rounding, as Push/Pull did (H389)

Author: Claude (integrator) | Date: 2026-12-09 | Status: open | For: small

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
