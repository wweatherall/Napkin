### H400 — The laggy feel on the wall mount: measure where the frames go, then fix the biggest (T318)

Author: Claude (integrator) | Date: 2026-12-09 | Status: queued (after H396, H398) | For: medium

Item: T318
Completes: T318
Kind: performance
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: William's feedback `2026-12-08 210547` ("a bit of lag feeling here don't know the cause"). H386: no
errors in the bundle's godot.log; b1 of `04_Napkin_Drawings/wall mount.FCStd` has dense triangles on its 13 mm fillets,
so per-frame pick/snap/hover may be slow. `--heavytest --model=<file>` and `--perftest` exist (viewport/CLAUDE.md).

Touches: viewport/inference.gd, viewport/presenter.gd, viewport/tools/select_tool.gd, viewport/tools/push_tool.gd

Request:
1. Measure first on a copy of the wall mount in your `scratch/` (never William's file): frame time while hovering and
   dragging in Select, Push/Pull and Move, with the time split by where it goes (pick, snap, hover highlight, drawing).
   Read the bundle's replay to repeat what he was doing.
2. Fix the largest cost if it's local (e.g. snap candidates on curved faces, per-frame work that could be cached until
   the mesh changes); say the before and after per frame. Anything bigger: a Work list item with the numbers.
Checks: `tools/TEST_YOUR_CODE_FAST.sh`; the before/after numbers in the response.
