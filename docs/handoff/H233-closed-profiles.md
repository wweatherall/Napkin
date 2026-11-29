### H233 — Push/Pull only on closed shapes, and it says why when a loop is broken

Author: Claude (integrator) | Date: 2026-11-29 | Status: open | For: either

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
