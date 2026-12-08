### H383 — Fix the four window-test failures from today's merges (T309)

Author: Claude (integrator) | Date: 2026-12-08 | Status: open | For: medium

Item: T309
Completes: T309

References: H375 (To a point), H378 (Group button), H381 (middle snapping). All three merged with the windowed lanes
skipped (no windows while William was away); this is their first windowed run, on main at d54c5a81:
`tools/quicktest.sh --viewport-only` -> QUICK 904 passed, 3 failed, 1 script error.

The failures, word for word:
1. `SCRIPT ERROR: Invalid call. Nonexistent function '_move_to' in base 'Node (harness.gd)'.` at
   viewport/tests/quick/connect.gd:163 (To a point's steps; the rest of that section never ran). The harness has
   `_mouse_to(p_model)` and `_drag_to(p_model, frames)` (viewport/tests/harness.gd).
2. `[snap] hovering near a corner still snaps to endpoint  { "hit": true, "point": (310.0, 230.0, 0.00006), ...
   "ground": true, "snap": "grid" }`: the probe at the board's corner + (-3, -3) px landed on the ground beyond it.
3. `[groups_ui] breadcrumb names the entered group 'Group 1' with a group icon  ["Group 1", 1]`: the row has the name
   but only one child (no TextureRect).
4. `[groups_ui] Ungroup from the Group menu ungroups them and clears the dashed outline  { "b1": "", "b2": "", "b3": "" }`.

Reading path: viewport/tests/harness.gd; the three test files; viewport/level_trail.gd (the group icon row, H378);
viewport/menus.gd `open_group_menu` and viewport/ui.gd `pick_group` (H378); viewport/inference.gd centre pass (H381).

Touches: viewport/tests/quick/connect.gd, viewport/tests/quick/snap.gd, viewport/tests/quick/groups.gd,
viewport/level_trail.gd, viewport/menus.gd

Request: for each, find whether the test or the app is wrong, and fix that one. Say which in the response, one line
each. An app fix that changes what William sees is allowed only if it makes the app do what H378's or H381's brief
asked (I103, I104); anything else, ask. Run the three sections in windows (`tools/quicktest.sh --section <name>`;
the screen is usable now) and the whole quick test before submitting, and include its viewport line in Result.
Check also that To a point's remaining steps (after line 163) pass once they run.
