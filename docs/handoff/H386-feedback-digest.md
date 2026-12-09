### H386 — William's app feedback from 2026-12-08 evening: reproduce, small fixes, To-dos

Author: Claude (integrator) | Date: 2026-12-08 | Status: answered | For: medium

Kind: feedback digest
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: William's feedback bundles below, all on `04_Napkin_Drawings/wall mount.FCStd`, app b6ad69eb. Already
handled by the integrator, so not listed here: `204843` (lost board: its own job, H385), `211216`, `210831`,
`211543`, `205735`, `210230` (praise, passed on), `211935` (countersunk screw holes: a Work list item for William).

Touches: viewport/ (small fixes only, each named), 03_Past_Decisions/ (To-dos)

Request:
1. Read each bundle with `python3 tools/READ_WILLIAMS_FEEDBACK.py "<name>" --no-mark` (the merge marks them read). Look
   at its screenshot.png; its state, replay and godot.log say what tool he was in and what he did.
2. Sort each into one of three, in the response, one line per bundle:
   - **Bug, small fix** (P22: nothing he'd notice beyond the bug going away, ~30 lines, no protocol, file format or
     saving): reproduce it in a quick test or feature test, fix it on your branch, name the file under `Changed from
     the brief:`.
   - **Bug, bigger**: reproduce it if you can and write a Work list item (`python3 tools/RECORD_A_DECISION.py`, kind T)
     saying what you saw, where the code is, and what a fix would take.
   - **Idea or design question**: write a Work list item in William's words with your recommendation and, where he
     asked, what SketchUp (and Blender/FreeCAD, where he named them) does (G03). Don't build it.
   Don't ask William one question per bundle: he reads the To-dos. Ask (`job.py wait`) only if a small fix can't go on
   without his answer.
3. Notes from the integrator, to save you reading:
   - `210807` and `211323`: a highlighted line left over from an earlier pull stays on screen and gets in the way of
     the fillet; likely one bug, reported twice.
   - `211033` has two points: the fillet draft needs a larger circle so it reads as round, and Cmd-Shift-F (feedback)
     doesn't fire while a toolbar menu is open; `211055` is the same as the second ("feedback can't be triggered from
     menu items"), so one fix for both if it is small.
   - `205545` ("I can't push this face") and `204957` (no parallel guide line): reproduce from the replay before
     deciding they're bugs.
   - `210132` (click blank space to leave a group): SketchUp does close the group when you click outside it; say how.
   - `211818` (push/pull on a filleted edge; should fillets always come last in FreeCAD's order?) and `211704` (edit a
     fillet's radius afterwards, per corner) are design questions for one Work list item each, with a recommendation
     that fits G02 (ordinary editable FreeCAD features).

Checks: `tools/TEST_YOUR_CODE_FAST.sh` if you change code; none otherwise (G15).

Result line: how many bundles, how many small fixes, how many Work list items written.

William's feedback
- bundle: 2026-12-08 204745
- bundle: 2026-12-08 204957
- bundle: 2026-12-08 205031
- bundle: 2026-12-08 205545
- bundle: 2026-12-08 205949
- bundle: 2026-12-08 210132
- bundle: 2026-12-08 210445
- bundle: 2026-12-08 210547
- bundle: 2026-12-08 210647
- bundle: 2026-12-08 210807
- bundle: 2026-12-08 211033
- bundle: 2026-12-08 211055
- bundle: 2026-12-08 211323
- bundle: 2026-12-08 211704
- bundle: 2026-12-08 211818

Response (Gemini, gemini/h386-feedback-digest, a0b76c62):
- `2026-12-08 204745` — **Idea or design question** (`T-new-1`): Board history scrubbing in Properties panel (rollback/step preview through a board's FreeCAD features).
- `2026-12-08 204957` — **Bug, bigger** (`T-new-2`): Guide tool starts a guide point instead of a parallel guide near `b1`'s filleted corner (`guide_tool.gd`, `inference.gd`: `hit.edge_direction` is zero on curved/filleted faces).
- `2026-12-08 205031` — **Idea or design question** (`T-new-3`): Arrow-key axis locks (`Right`/`Left`/`Up`) in Guide tool matching Move tool (G05).
- `2026-12-08 205545` — **Bug, bigger** (`T-new-4`): Pushing `b1`'s 1.325 mm left face bordered by 13 mm fillets in `wall mount.FCStd` (`push_tool.gd`, `worker/push_pull.py`); replay shows repeated small drags/clicks produced no op.
- `2026-12-08 205949` — **Idea or design question** (`T-new-5`): Multi-scale / fractal-like zoom lines where fine line clusters merge into coarser major lines when zooming out.
- `2026-12-08 210132` — **Idea or design question** (`T-new-6`): Clicking blank space in Select tool leaves the active group one level up (matching SketchUp; Blender deselects on empty click and uses Tab for Edit Mode).
- `2026-12-08 210445` — **Bug, small fix**: Axis-locked Move (`mode == "axis"`) in `viewport/tools/move_tool.gd` now snaps to distinct points (`endpoint`, `midpoint`, `centre`, `guide crossing`) on boards outside the moving unit and projects onto the locked axis; tested in `viewport/tests/quick/move.gd` (`move_axis_lock_midpoint`).
- `2026-12-08 210547` — **Bug, bigger** (`T-new-7`): Lag feeling on `wall mount.FCStd` (`godot.log` clean; dense tessellation meshes on filleted corners in `b1` likely slow pick/snap/hover).
- `2026-12-08 210647` — **Idea or design question** (`T-new-8`): Distance box keeps last move distance highlighted in blue (Mac convention) so typing replaces it.
- `2026-12-08 210807` — **Bug, bigger** (`T-new-9`, shared with `211323`): Leftover `region` `line` drawing (`r16` from `through` cut `pp13` in `ops.json`) stays visible on `b5` because `consumed_rects()` (`viewport/document.gd`) intentionally leaves `region` drawings unconsumed (`test_document.gd:277`).
- `2026-12-08 211033` — **Bug, small fix** (two points, shared with `211055`): (1) Enlarged the `fillet` icon arc in `viewport/icons/build_icons.py` (`A7 7` -> `A12 12`) and rebuilt `fillet.svg` / `fillet_dark.svg` so the corner reads as round; (2) Handled `Cmd+Shift+F` in `keys.before_gui()` (`viewport/keys.gd`) so it fires even when a toolbar `PopupMenu` is open, tested in `viewport/test_tools.gd`.
- `2026-12-08 211055` — **Bug, small fix** (same as `211033` point 2): `Cmd+Shift+F` now triggers feedback from open toolbar menus via `keys.before_gui()`.
- `2026-12-08 211323` — **Bug, bigger** (`T-new-9`, shared with `210807`): Leftover `r16` line interferes with Fillet, and `fillet_tool.gd` (`ctx.view.dashed(all, BLUE)`) draws 3px dashed blue over 2px black edges, making single highlighted edges faint.
- `2026-12-08 211704` — **Idea or design question** (`T-new-10`): Edit fillet radius afterwards (and per corner) via ordinary editable FreeCAD features (`PartDesign::Fillet` `Radius` / `property_edit` or `Part::Fillet` variable-radius edges, G02).
- `2026-12-08 211818` — **Idea or design question** (`T-new-11`): Push/pull on a filleted edge / keeping `PartDesign::Fillet` last in FreeCAD's feature tree (G02).

Changed from the brief:
- `viewport/tools/move_tool.gd` (axis-locked point snap projection)
- `viewport/tests/quick/move.gd` (`move_axis_lock_midpoint` test)
- `viewport/keys.gd` (`Cmd+Shift+F` in `before_gui`)
- `viewport/test_tools.gd` (`before_gui` feedback shortcut test)
- `viewport/icons/build_icons.py`, `viewport/icons/fillet.svg`, `viewport/icons/fillet_dark.svg` (larger fillet icon arc)

Checks: `tools/TEST_YOUR_CODE_FAST.sh` passed (parse passed in 10 s; all 37 feature suites passed including `TOOL TESTS: 20 passed, 0 failed`; `QUICK 915 passed, 0 failed in 28.1 s`).
Result: 15 bundles, 3 small fixes (covering 4 bundles: 210445, 211033, 211055), 11 Work list items written (T-new-1..T-new-11, covering the remaining 11 bundles).
