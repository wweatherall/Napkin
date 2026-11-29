### H233 — Push/Pull only on closed shapes, and it says why when a loop is broken

Author: Claude (integrator) | Date: 2026-11-29 | Status: answered | For: either

References: I81 (read it first), G10, H211. William, 2026-11-28: "only complete circles work for that, or complete
polygons."

Today: not checked. Find out first what Push/Pull does after a move or edit breaks a closed line loop (rectangle or
polygon drawn from lines, loose ground loops, a loop on a face), and report it.

Reading path: viewport/tools/push_tool.gd; viewport/profiles.gd (`_refresh_loop_drafts`, `register_rect`);
viewport/regions.gd; worker/model.py (profiles).

Touches: viewport/tools/push_tool.gd, viewport/profiles.gd, viewport/regions.gd, viewport/test_regions.gd,
viewport/tests/quick/line.gd.

Request: a broken loop is no longer pushable: its fill goes, and trying to Push/Pull its edges says why in plain words
(G10). A loop closed again is pushable again. Edges still select one at a time.

Checks: tests for breaking a loop by moving one edge, by deleting one, closing it again, and undo of each.

What can fail (P42):
- A stale fill or cached region still accepting a push after the loop is broken.
- Ends that miss by less than the snapping tolerance: use the tolerance the regions code already uses.

Response — Codex, 2026-11-29:

Architecture: `viewport/profiles.gd` validates saved native outline drafts against live edges and the journal's line edits. Replacement edges close a live region even when FreeCAD has removed the native outline.
Architecture: `viewport/tools/push_tool.gd` uses `viewport/regions.gd` to tell whether a picked drawing edge still bounds a face. Push/Pull revalidates its picked drawing region before committing if the line geometry changed.

Branch `codex/h233-closed-profiles`. Code commits `ab23039` and `c2f28d4`.

Before the fix, moving or deleting one edge removed the fill on a ground chain, an independent ground loop and a chain on a board face. Push/Pull gave no reason on the ground and started a whole-board-face push when clicked on the remaining edge of the loop on the board. Rebuilding with a replacement edge could resurrect a native outline that FreeCAD had removed. The first regression run reproduced all eight failures.

Push/Pull now uses the existing closed-loop rejection when the picked drawing edge bounds no face. An open loop cannot leave a cached push target after Undo or restore its fill when a pending push is dropped. Reclosing with a replacement edge uses the current line geometry, which FreeCAD confirmed by volume on all three fixtures. Each edge remains individually selectable.

The tests cover Move, Delete, Undo of both, replacement and draft rebuild, Undo during a push, and dropping a pending push. The region checks cover gaps of 0.0004 mm and 0.01 mm on opposite sides of the existing 0.001 mm tolerance, plus a line that splits a stock face and one that stops short.

Changed from the brief: the commit hook regenerated `docs/dependency-map.md` to record Push/Pull's dependency on the regions code.

Result: c2f28d4; full merge gate passed with 518 viewport checks, 71 region checks and no known failures; broken line loops lose their fill and reject Push/Pull until closed again.
