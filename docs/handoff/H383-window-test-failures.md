### H383 — Fix the four window-test failures from today's merges (T309)

Author: Claude (integrator) | Date: 2026-12-08 | Status: answered | For: medium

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
viewport/level_trail.gd, viewport/menus.gd, viewport/selection.gd, viewport/tools/push_tool.gd

Request: for each, find whether the test or the app is wrong, and fix that one. Say which in the response, one line
each. An app fix that changes what William sees is allowed only if it makes the app do what H378's or H381's brief
asked (I103, I104); anything else, ask. Run the three sections in windows (`tools/quicktest.sh --section <name>`;
the screen is usable now) and the whole quick test before submitting, and include its viewport line in Result.
Check also that To a point's remaining steps (after line 163) pass once they run.

Messages: 18:56 integrator-maple-1207-225145: Your scope question is answered: yes, change viewport/tools/push_tool.gd:1204 to r.direction, add it to Touches, name it in your submit note, then carry on.

Response (Gemini, 2026-12-08):
1. `connect.gd:163` (`_move_to`): **Test was wrong** (plus one app bug in the unrun steps below it) — replaced nonexistent `harness._move_to` with `harness._drag_to(..., 4)`, replaced nonexistent `harness._type_text` with `harness._type` (4 places), fixed `to_point_cut`'s seed rect to use unprefixed `"b1"` and corner `[30, 30, 20]` (dropping invalid `"at"`), and fixed `viewport/tools/push_tool.gd:1204` where `_to_point_hover` read `r.dir` instead of `r.direction`.
2. `snap.gd:25` (`hovering near a corner still snaps to endpoint`): **Test was wrong** — offset `Vector2(-3, -3)` projected above the top face onto the ground plane (`z=0`), so `m.snap` filtered out `z=18` endpoints; changed the probe to `harness._screen_of(Vector3(297, 197, 18), Vector2.ZERO)` on the top face near the corner.
3. `groups_ui` breadcrumb group icon: **App was wrong** — `viewport/level_trail.gd` called `load("res://icons/group.svg")`, which returns `null` from source without imported `.svg` resources; added `_group_texture()` loading the SVG via `Image.load_svg_from_string(..., 2.0)` + `ImageTexture.create_from_image` (matching `ui.gd:icon_for`), with `ResourceLoader.exists` fallback for the built app.
4. `groups_ui` Ungroup clears dashed outline: **App was wrong** — `doc.synced` ran `history._on_synced` (`show_confirmed` -> `selection_view.show_selection()`) before `sel.update_level_paths()`, so `_group_outline` still saw the old `_level_paths`, and `update_level_paths()` did not emit `selection_changed` when `context` stayed empty; updated `viewport/selection.gd` (`update_level_paths`) to emit `selection_changed` when `_level_paths` changes while `selection` is non-empty and not cleared.

Scope answers (integrator):
- `viewport/selection.gd`: "Yes: edit viewport/selection.gd for that, emitting selection_changed only when _level_paths actually changed and the selection is non-empty (so nothing else fires more often). Listeners of selection_changed run more often then: check the toolbar and panel still behave (the groups and selection sections), and note it under 'Changed from the brief'."
- `viewport/tools/push_tool.gd:1204`: "Your scope question is answered: yes, change viewport/tools/push_tool.gd:1204 to r.direction, add it to Touches, name it in your submit note, then carry on."

Changed from the brief: edited `viewport/selection.gd` (`update_level_paths` emits `selection_changed` on non-empty selection when `_level_paths` changes without clearing selection) and `viewport/tools/push_tool.gd:1204` (`r.dir` -> `r.direction`), both approved by the integrator via scope questions and added to `Touches`.

Result: windowed sections pass (`connect` 22/22, `snap` 9/9, `groups` 11/11, `selection` 60/60); full `tools/TEST_YOUR_CODE_FAST.sh` passed — parse + all 37 feature suites (SELECTION TESTS 67/67, SCENARIO TESTS 2172/2172) + viewport: `QUICK 914 passed, 0 failed in 27.9 s (6 windows side by side)`.
