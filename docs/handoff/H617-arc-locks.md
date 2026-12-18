### H617 — Arc: arrow-key locks for the 2-point arc's chord and plane (T388)

Author: opus-integrator | Date: 2026-12-17 | Status: answered | For: small
Kind: feature
Item: T388
Completes: T388
References: T388, T314, G05, G03

Today (2026-12-17): `tools/tool.gd` has the shared arrow-key locks (`axis_lock_key`: Right/Left/Up lock the red, green or
blue axis, the same key again locks the plane, again frees it; `perp_lock_key` on Down). Line, Move, Push and Guide use
them; Rotate has its own copy (rotate_tool.gd:104). `arc_tool.gd` handles no arrow key.
William's bundles: "~/Documents/Napkin/Feedback/2026-12-17 222126" ("2 point arc should have the ability to lock a plane with the arrow keys") and
"~/Documents/Napkin/Feedback/2026-12-17 222311" ("should be able to run the line on an axis as well"). He pressed Up, Down and Left mid-arc and nothing locked.
Touches: viewport/tools/arc_tool.gd, viewport/tools/tool.gd, viewport/tests/quick/arc.gd
(not viewport/test_tools.gd: the cases go in tests/quick/arc.gd) (not viewport/model_files.gd: the locks live in the gesture state, cleared with it)

Request:
- The 2-point arc's first stage (start to end, the chord) takes `axis_lock_key` as Line does: an arrow locks the chord to
  that axis, the same arrow again locks the plane, again frees. Same hint text and guide colours as Line (G05: one key per
  idea, the same in every tool).
- Its bulge stage keeps the plane the arc was started in when a plane is locked, so the arc can be drawn standing up off
  a face (the reason he asked).
- Use the shared helpers in tool.gd; don't add another copy.

What can fail:
- A lock left on after Esc or a finished arc. Check: tests/quick/arc.gd case that locks, finishes, starts again and finds it free.
- Typed chord lengths must still go along the locked axis. Check: a typed length with a lock on.

Checks: quick test; a case per lock (axis, plane, free) on the 2-point arc.


## Response (2026-12-17, claude-teak-1217-230232, branch claude/h617-arc-locks, 1c2c3397)
The 2-point arc's chord stage now takes the shared `axis_lock_key` (Right/Left/Up: axis, plane, free). Axis lock runs the chord along that axis (projected into the arc's plane) with `dir_dest`, shared guides and label; typed lengths follow the locked direction. A plane lock turns the arc's plane to the one square to that axis (free plane, off any face) and the bulge stage keeps it; free restores the starting plane. Locks live in the gesture state, so Esc and finishing clear them. Hint carries the shared `arrows lock axis`. New quick case `_arrow_locks` in tests/quick/arc.gd (axis, typed length, Esc, fresh start, plane, free). Quick green (1542). Not seen by eye in the real app.
Changed from the brief: none; Line itself only has the perp (Down) lock, not the axis arrows, so I followed Move/Push/Guide's use of the shared helpers; same helpers and hint text.
Behaviour choices: an axis square to the arc's plane leaves the chord free with a status line; G05. Down (perpendicular) lock not added to the arc; not asked for.
Follow-up: Line's chord could take the axis arrows too ("run the line on an axis", William's second bundle); this brief only covered the arc.
Result: 1c2c3397; quick green 1542; arc chord takes arrow-key axis/plane locks, bulge keeps the locked plane.
