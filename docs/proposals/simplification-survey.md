# Simplification survey, 2026-12-21

Ten to-dos from a survey William asked another Claude session (comitatus-55) for. Kept as written; paths are at af17e7d1.
Read from the code only: nothing was run, so reproduce every bug first (P115).

## 1. A FreeCAD save should update the model (likely bug)

William, 2026-12-21: "if you haven't done anything in Napkin and you save in FreeCAD, it shouldn't notify you. It should just update the drawing, right? It should only notify you if there's actual conflicts."

**Likely bug.** H639 (T413, A70-A72) built this, but a normal FreeCAD save of an open model seems never to reach it:
- `viewport/document.gd:381` sends `branch: true` when the save is flagged `freecad` (`Session.is_freecad_save`, worker/session.py:1017).
- `worker/serve.py:517` then calls `record_freecad_save` (H530, I106), which keeps Napkin's version and makes FreeCAD's a branch.
- `reload_outside`, `_read_back` and `come_back.py` run only without that flag. `test_come_back.py:214` calls `reload_outside()` directly, so it doesn't cover the choice.

**Job:**
1. Reproduce through the real route (P115): a window with a model open, a length changed and saved in FreeCAD.
2. When Napkin has not changed since the version FreeCAD opened, take the save through `reload_outside` / `come_back`, and say briefly in the status line what came in.
3. When both changed, keep today's behaviour (FreeCAD's save as a branch) until to-do 2.
4. A save that changed only drawings still merges into Napkin's line (I106).
5. Test the route itself, from the window's message to the model.

Compare against the version FreeCAD opened, not only against unsaved actions: Napkin autosaves in under a second.

**Related open items:** T418 (follow-ups to H639/H640: some edits still fall back to the whole save) matters once this route is live. T375 repairs a retry of the older branch-recording route; decide after to-dos 1 and 2 how much of it is still needed, before briefing it.

## 2. Both sides changed: keep both, ask only on a conflict

After to-do 1. Needs a ruling and a mock-up for William first (C13).

William, 2026-12-21: when you get back to Napkin it should notify you, "and then you can either switch to that branch. Stay in your Napkin branch, or try to merge them", then: "It should only notify you if there's actual conflicts."

Proposed to him as a table; he agreed with the principle and has not commented on each row:

| Since FreeCAD opened the file | Napkin does |
|---|---|
| Only FreeCAD changed it | Updates the model, no question (to-do 1) |
| Both changed different things | Keeps both, no question |
| Both changed the same thing, or one deleted what the other edited | Asks: Merge, Switch or Stay |
| Both changed it, and FreeCAD's change has no Napkin action (e.g. Thickness) | Asks: Switch or Stay |

**Not confirmed by him:** in a merge FreeCAD's value wins, shown first ("Board 3's length: 600 here, 650 in FreeCAD"). The question is a small bar that doesn't block; ignoring it means Stay.

**Ruling:** replaces the part of A72 that moves Napkin's actions to a branch whenever both changed. A70 and A71 stand when only FreeCAD changed the file.

**Already there:** `come_back.translate` turns FreeCAD's edits into ops; `document.gd:690` `apply_branch` replays a branch onto the current model (H531); switching to a `freecad_save` branch works from Model history.

**Then simplify:** one route for a FreeCAD save instead of two. Check whether `keep_mine` and its recovery states (save_prompts.gd, serve.py) are still needed.

## 3. A profile cut on a row probably reaches one copy (likely bug)

`_profile_op` (`worker/profiles.py:291`) calls `holes_off` / `holes_on` but never `begin_source_edit` / `finish_source_edit` (`worker/feature_stack.py:118`). Fillet, chamfer and hole all do (`fillet.py:740`, `:1043`, `hole.py:182`). On a LinearPattern or PolarPattern row the pipe would go on top of the pattern instead of under it.

**Job:** reproduce it on a linear and a polar row; fix it so every copy gets the profile, as Fillet does; add the scenario check. If to-do 6 comes first, it fixes this.

## 4. Four small likely bugs from copies that drifted

Reproduce each on main first (P115). Light path (P22) if small.

- **To a point snaps to points behind the camera:** `viewport/tools/push_tool.gd:1560` and `:1574` read `project().get("front", true)`, but `Inference.project` returns `behind` (`inference.gd:797`), so the check always passes.
- **Uneven chamfers may preview with sides swapped under Push/Pull:** `push_tool.gd:817-827` lacks Fillet's `_reference_is_first` step (`fillet_tool.gd:433`). Share one function.
- **Circle and Polygon may start on a board outside the entered group:** `circle_tool.gd:83` and `polygon_tool.gd:98` call `edit_blocked(p["body"])` before working out which board a clicked drawing is on; Rectangle does it after.
- **Feedback always logs the first fit mode:** `feedback.gd:218` reads `state.fit_mode`; the value is in `state.edge_fit.fit_mode`.

## 5. Remove unused code (quick)

Each was grepped: only its definition remains in the app and its tests. Re-check on main before deleting.

- viewport: `menus.gd` trim_panel_open; `profile_library.gd` preset_names, preset_segments; `selection.gd` can_ungroup; `ties.gd` is_tie_visible; `waves.gd` waits_for_root; `rotate_tool.gd` _plane_basis; `grid.gd` GRID_EXTENT; `main.gd` fx_points; `profile_editor.gd` _last_down; `save_prompts.gd` leave_asked; `tool.gd` DISTANCE_DISPLAY_FORMAT, DIMENSIONS_DISPLAY_FORMAT (and their lines in viewport/tools/AGENTS.md).
- worker: `plane_fit.py` _unwrap_mirror, _fit_refusal; `hole.py` _on_surface.
- `units.gd` parse_length, parse_pair, _number: only tests use them; move the round-trip check to `evaluate_length`.
- `board_kinds.py` ShownAnswers.steps_back: True for every kind, so its refusals can't run (model.py, naming.py, export.py, object_properties.py, board_steps.py).

Not in this job: `quantity.gd` and the old-file updater, which wait on William.

## 6. One way to place a feature; Fillet and Chamfer as one operation

William plans to simplify this code. No change to what he sees.

- **Placing:** each feature assembles `begin/finish_source_edit` and `holes_off/on` by hand (`fillet.py`, `profiles.py`, `hole.py`), and profiles missed one (to-do 3). One shared context manager does both.
- **One operation:** `op_fillet` (`fillet.py:713`) and `op_chamfer` (`:1016`) are near copies, and Properties resizes them a third way (object_properties.py, reported by the survey, not re-checked). One value for radius or size/size2/angle/flip, one op body, one resize that Properties also calls.
- Later, separately: the several ways of finding an edge again (reported, not re-checked; matching strictness makes it riskier).

Keep the op names and saved files as they are. T540 (curved run-outs) waits for this.

## 7. One answer to which boards an action touches

Each op's CONTRACT declares `refers_to` and `creates`, and the window reads them. The declarations have gaps, so other lists grew:
- `profile_cut` and `profile_add` declare `refers_to: []` though both name a board (`worker/profiles.py:67`, `:90`).
- `document.gd:1234` `_op_touches` leaves out fillet, chamfer and both profile ops; it decides which later actions join a rejection.
- `document.gd:635` `_board_references` walks the whole op to make up for gaps; `:1058` `_OP_ID_*` and `main.gd:734` `_history_affected` are more lists. `worker/session.py:71` `_op_id_strings` and `:157` `creations` are reported as the worker's copies.

**Job:** declare complete paths, add what an op changes, check with one test that every ID-bearing field is declared, then replace the lists with one reader per side. ID reservation must stay a superset for old journals. Ask first whether rejection grouping should change for fillets and profiles, or only be shown to.

## 8. Circle and Polygon share one base

First suggested 2026-11-30 (docs/proposals/code-probe-duplicates.md, item 1) and still true: `viewport/tools/circle_tool.gd` and `polygon_tool.gd` are the same centre-then-radius gesture written twice. One base script with no TOOL constant; Polygon keeps its sides, direction and typed `8s`. Fixes their half of to-do 4 once.

Same review, also still there: region faces built twice (`regions.gd`) and the Properties fit controls pasted twice (`property_panel.gd`).

## 9. One check for boards that would follow each other in a loop

Three partial graphs: `dependency_reaches` (`worker/plane_fit.py:1152`: fits, face ties), `_tie_reaches` (`:1700`: board ties, attachments) and `_tape_reads` / `_tape_loops` (`worker/links.py:553`: tape links, face ties). The fit check doesn't see board ties; the tape check sees neither fits nor board ties. So a mixed loop may get through.

**Job:** try to build a mixed loop first. Then one `reads(board)` listing everything a board follows, and one walk. Some loops allowed today would be refused, with a reason (G10).

## LATER. Later, after the door: one way to convert a row

Not to brief yet. Door work uses rows, so William was told this waits until the door is built.

Turning a row into a Draft row is written about five times (`rows.py:296`, `:636`, `:1099`; `push.py:758`, `:847`). `_row_of_part` carries mirrors over; the survey found no sign of it in `convert_linear_to_point`. `rows.py:1212` and `push.py:1436` rebuild outside cuts in nearly the same code: a safe first step. `move.py:463` still makes the "legacy" kind of row for copies in groups; changing that alters the FreeCAD file, so it's William's call.
