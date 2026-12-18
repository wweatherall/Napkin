### H630 — Line takes the arrow-key axis and plane locks (T398)

Author: opus-integrator | Date: 2026-12-18 | Status: answered | For: small
Kind: feature
Item: T398
Completes: T398
References: T398, T388, G03, G05

Today (2026-12-18): H617 (merged d8f0eac7) gave the 2-point arc's chord the shared `axis_lock_key` from tool.gd
(Right/Left/Up: axis, plane, free), as Move, Push and Guide have. Line has only the perpendicular (Down) lock.
William's bundle (2026-12-17): "run the line on an axis".
Touches: viewport/tools/line_tool.gd, viewport/tests/quick/line.gd
(not viewport/tools/tool.gd: the shared helpers are already there; say so if they need a change)
(not viewport/test_tools.gd: cases go in tests/quick/line.gd)

Request:
- Line takes the arrow-key axis and plane locks the same way the arc does (H617's code in arc_tool.gd is the model):
  same helpers, guides, labels and hint text; typed lengths follow the locked direction; Esc and finishing clear them.
- Keep the Down (perpendicular) lock working as it does now.
- Tests in tests/quick/line.gd: axis lock, typed length along it, plane lock, free, Esc, and the Down lock unchanged.

Response — claude-h630 (Haiku 5.5), 2026-12-18: branch claude/h630-line-arrow-locks, commit 2b9a1dd5. Line's gesture
now takes Right/Left/Up through the shared `axis_lock_key`, as the arc does: an axis lock runs the segment along that
axis (its drag uses `dir_dest` and `axis_lock_guides`, the marker and tip carry `axis_lock_label`); a second press
stands the line in the locked plane through its start; a third frees it and restores the starting plane. Typed lengths
go along the locked axis (and along the locked direction even before the cursor has moved). Esc and finishing clear the
lock. The hint gains `AXIS_LOCK_HINT`. Down (perpendicular) is unchanged. tool.gd untouched.
Tests: tests/quick/line.gd `_arrow_locks` (axis lock, drag on the axis, typed 80 along it, Esc clears, plane lock on the
ground keeps the ground plane, green plane stands the line through the origin and holds a drag in it, third press frees
and restores n0, Esc). Quick test: `line_locks` 10/0; the existing Down-arrow case still passes; overall QUICK 1622 passed,
0 failed; feature tests all pass.
Changed from the brief: none.
Behaviour choices: a chain (second segment on) keeps the plane its first segment set, so a plane lock there is refused
with "A chain stays in its first plane" and the lock returns to free; cycling the axis lock during a chain never reverts
the plane to the starting one. Reason: a chain's points must stay coplanar for its outline. Also: a chain segment still
clears the lock on commit, as before (the plane it was set in stays).
Follow-up: viewport/tools/CLAUDE.md still lists the shared arrow locks as used by Move, Push/Pull and Guide only, and
says Line's typed lengths "follow the cursor"; Arc was never listed either. Left for a docs pass (not in Touches).
For the integrator: merge branch claude/h630-line-arrow-locks (2b9a1dd5) after the normal gate.
Result: 2b9a1dd5; quick 1622/0 (line_locks 10/0); Line takes the arrow-key axis and plane locks like the 2-Point Arc
