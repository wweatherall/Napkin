### H397 — Guide tool: a parallel guide from an edge next to a fillet (T313)

Author: Claude (integrator) | Date: 2026-12-09 | Status: queued (after H396) | For: medium

Item: T313
Completes: T313
Kind: bug
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: William's feedback `2026-12-08 204957` ("I'm having trouble getting a parallel guide line with the guide
tool"). H386 reproduced it from the replay: on b1 of the wall mount, a drag from near a filleted corner starts a guide
point, because `hit.edge_direction` is zero on curved faces (viewport/tools/guide_tool.gd, viewport/inference.gd).
Queued after H396, which reworks guide_tool.gd's locks.

Touches: viewport/tools/guide_tool.gd, viewport/inference.gd, viewport/tests/quick/guides.gd

Request: a drag that starts on or within the edge snap radius of a straight edge makes a parallel guide even where a
curved face meets it; a drag on a curved face away from straight edges still starts a guide point, and the cue
(tooltip/hint) says which one you're starting before you drag, so it's never a surprise. Reproduce on a filleted seed
first. Checks: `tools/TEST_YOUR_CODE_FAST.sh`; a quick step dragging a parallel guide from a straight edge beside a
13 mm fillet.
