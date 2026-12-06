### H300 — Corner arcs tug harder, and the next corner offers the same size

Author: Claude (integrator) | Date: 2026-12-05 | Status: answered | For: medium

Completes: T242

References: I88 (William, 2026-12-05: corner arcs felt hard to land, and two arcs across from each other hard to
make the same; he agreed to a stronger tug at 28 px and a same-as-last target); I61 and H086 (an arc on a corner
is tangent); I03 (`SNAP_PX`, the reach every other snap keeps); I63 (live tunables in `preferences.json`).

Today: in viewport/tools/arc_tool.gd a 2-Point arc started with a point snap on an outline edge collects the
face's `corners` (`_start`). Moving to the second point, `_snap_corner` offers the end on the adjoining edge at
the same setback, but only when the plain snap (`_snap`) already landed on a point snap there, and only within
`ctx.pick.snap_radius()` (14 px). The bulge (`_follow`, SHAPE stage) is tangent when the cursor is within the
same 14 px of `fillet[1]`. On-edge snaps (8 px) and the corner's own endpoint sit beside both targets, so a few
pixels off gives an almost-tangent arc. Nothing remembers the last corner arc's size; `50r` typed on each corner is
the only exact way to match two.

Reading path: arc_tool.gd `_start` → `_corners` → `_follow` → `_snap_corner` → `_fillet` → `typed` (the `r` case)
→ `_commit_fillet`; tools/tool.gd `drag_px` (how a live tunable sits there); preferences.gd `DEFAULTS` / `RANGES`;
live_preferences.gd `_apply_preferences` and `_live_tuning`; tests/quick/arc.gd `_rounded_corner`, `_angled_corner`.

Touches: viewport/tools/arc_tool.gd, viewport/tools/tool.gd, viewport/preferences.gd, viewport/live_preferences.gd,
viewport/test_preferences.gd, viewport/test_tools.gd, viewport/tests/quick/arc.gd, viewport/tests/quick/preferences.gd,
viewport/tools/CLAUDE.md.

Request:
1. A tunable `ARC_TANGENT_PX` = 28.0 (range 2–80): `const ARC_TANGENT_PX` and `static var arc_tangent_px` in
   tools/tool.gd beside `drag_px` (tools may read tool.gd's statics; they never read Inference's directly). Add it
   to preferences.gd `DEFAULTS` (after `HOLD_MS`) and `RANGES`, and to live_preferences.gd `_apply_preferences` and
   `_live_tuning`, so editing `preferences.json` changes it live like the others.
2. The tangent end: while placing the second point of a corner arc, the end at equal setback wins when it is within
   `arc_tangent_px` of the cursor on screen, whatever the plain snap found, except an endpoint snap nearer the
   cursor than the tangent end (so ending on a real vertex still works). Drop the `_point_snapped(p)` precondition
   in `_snap_corner` for this; the start's own condition (`first_snap`) stays. The marker and saved `snap_end` are
   as today.
3. The tangent bulge: in `_follow`, `state.tangent` uses `arc_tangent_px` instead of `snap_radius()`.
4. Same as last: remember the radius of the last corner arc committed while the window is open (a tool var, set in
   `_commit_fillet` from both a clicked and a typed `r` fillet: radius = setback × tan(half angle); undo doesn't
   clear it, a model switch does). When the Arc tool is idle in 2-Point mode and the cursor snaps on an outline
   edge that has a corner (found as `_start` finds corners, without starting), offer on that edge the point at
   setback = radius / tan(half angle) from each corner end whose setback fits the edge, within `arc_tangent_px`;
   the marker goes there and the tip reads exactly `Same as last arc (<radius>)` with `ctx.ui.format_length`
   (e.g. `Same as last arc (25 mm)`). Clicking there starts the arc as an on-edge snap, so steps 2 and 3 carry the
   same size to the end and bulge. Endpoint snaps nearer the cursor still win, so starting on a vertex works.
5. Update the arc line in viewport/tools/CLAUDE.md: the 28 px reach and the same-as-last start.

Must still work: a free 2-Point arc, Centre arcs, a corner arc on a non-square Line profile, `50r` and the largest
fillet message, starting on a vertex. The quick step "leaving the tangent bulge restores the free arc" drags to
(50, 50, 20) and tests the old reach: check it is still outside 28 px at its view, and move it farther if not.

Checks: quick arc steps: (a) at `_rounded_corner`'s view, the second point placed 20 px from the tangent end
(outside 14, inside 28) lands on it, and a bulge 20 px from the tangent midpoint is tangent; (b) after that corner
fillet, hovering the opposite corner's edge 20 px from its same-as-last point puts the marker on it with the tip
`Same as last arc (50 mm)`, and three clicks near the marked points give an arc whose radius matches the first
within 0.001 mm; (c) a typed `30r` fillet makes the next same-as-last radius 30 mm. test_preferences.gd: the
key order and ranges include `ARC_TANGENT_PX`. Quick test and gate pass.

Result line: the reach that felt right if you tried others; anything that competed with the new targets.

Brief effort: files_read=5 questions=1 revisions=0 full=false
Kind: feature

Response (Gemini, 2026-12-06, branch `gemini/h300-corner-arcs-tug`, commit `793899f6`):
- Added `ARC_TANGENT_PX = 28.0` (range 2–80) and `arc_tangent_px` in `viewport/tools/tool.gd`, `viewport/preferences.gd` (`DEFAULTS` after `HOLD_MS`, `RANGES`), and `viewport/live_preferences.gd` (`_apply_preferences`, `_live_tuning`).
- Updated `viewport/tools/arc_tool.gd`: `_snap_corner` drops `_point_snapped(p)` and uses `arc_tangent_px` (with endpoint snaps nearer the cursor still winning, and fallback `state.corner` preserved for `<n>r`); `_follow` uses `arc_tangent_px` for `state.tangent`; `_commit_fillet` records `last_corner_radius` from both clicked and typed `r` fillets; `_idle_snap` offers `Same as last arc (<radius>)` within `arc_tangent_px` on outline edges with fitting corners (endpoint snaps nearer the cursor still win).
- Updated `viewport/tools/CLAUDE.md`, `viewport/test_preferences.gd`, `viewport/tests/quick/preferences.gd`, and `viewport/tests/quick/arc.gd` (with `(50, 50, 20)` confirmed outside 28 px, plus 20 px tangent end/bulge, `Same as last arc (50 mm)` opposite-corner match within 0.001 mm, typed `30r` update, and model-switch reset checks).
- Changed from the brief: `viewport/model_files.gd` (`_reset_model_state` clears `m.tools["arc"].last_corner_radius = 0.0` on model switch, matching `m.tools["move"]` there; P73).
- Tests: `TEST_YOUR_CODE_FAST.sh` passed on `793899f6` (parse 10 s, QUICK 589/589 in 185.1 s, all 33 feature suites including `test_preferences.gd` 201/201 and `test_tools.gd` 15/15); `TEST_BEFORE_MERGING.sh` passed (`GATE PASS`, 473 s; 1 load-spike flake in `[push] the save indicator says Saving..., then Saved` passed on rerun).
- Result: 28 px worked cleanly with no competing targets; endpoint snaps nearer the cursor still win at real vertices.
