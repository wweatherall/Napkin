### H317 — Native rows: Draft link arrays of Bodies and components (step 2)

Author: Claude (integrator) | Date: 2026-12-06 | Status: answered | For: large

Item: T255 | Builds on: H316

References: A54 (William, 2026-12-06, on H314's trial: each board is a PartDesign Body, rows are Draft link arrays; he
prefers PartDesign as 'lower burden intellectually on the user'), A53 (a pulled shape is a Pad in the board's Body; ⌥
makes a separate Body in a component), A52 (stacking: outside on the row, inside on the definition), I95 (solid
tools), A03 (geometric references; every sketch placed by Placement, never attached to a generated face), A22b and
Q18 (one boolean per run), G02 (the file stays a real, editable FreeCAD model). docs/spikes/t254/README.md is the
evidence and the plan: read it first, and reuse structures.py, features.py and edits.py where they fit. Breaking
changes are fine (William, 2026-12-06): old files are converted once from their journals (or remade); keep the old reader
until the converter is verified.
I82 (arrays, the SketchUp way; double-click enters), I69, T168 (keep the array when one copy moves: Ortho link array
for a regular row, converted to a Point link array on the first irregular move, per H229's docs/spikes/t168/).

Today: a row is one App::Link per copy plus an App::Placement holding Count (H314's "Today" tree).

Reading path: docs/spikes/t254/README.md, docs/spikes/t168/README.md; worker/move.py, worker/assembly.py,
worker/model.py, worker/export.py; viewport/selection.gd (how members are picked).

Touches: worker/move.py, worker/assembly.py, worker/model.py, worker/export.py, worker/mirror.py, worker tests and
scenario files, viewport/selection.gd if member paths change, worker/CLAUDE.md, docs/protocol.md,
viewport/main.gd (PROTOCOL_VERSION), worker/serve.py (PROTOCOL_VERSION), worker/test_link_composite.py (pins it).

Request:
1. A Move-copy row is one Draft Ortho link array of the Body (or of the component's App::Part); the first irregular
   move of one copy converts it to a Point link array and moves that station. Count and pitch edits are native.
2. Stable member identities through pick, move, detach, Make Unique, hide, delete and promoting the original.
3. Exports: TechDraw and STEP keep every member in its world place. FreeCAD's assembly STEP drops a row's world
   placement (H314): export the evaluated world shapes for STEP, with a test that checks member bounds.
4. Old journals with arrays replay into the new form (the converter from H316).

Checks: scenario: a row of 8, move copy 3 off the row, change the count to 5, Make Unique copy 2, undo each step;
STEP of the row has 8 solids at their world bounds; reopen in FreeCAD 1.1.4 shows one row with readable labels.
Gate passes.

Result line: object count for a row of 40; anything about member identity that needed care.

Kind: feature

Response: Gemini (gemini-birch-1206-173707) | Date: 2026-12-06
- Implemented native Draft Ortho Link Arrays (`ExpandArray = False`, `AlwaysSyncPlacement = True`) for Move-copy rows of `PartDesign::Body` boards and multi-Body `App::Part` components in `worker/model.py`, `worker/move.py`, and `worker/assembly.py`, with native `NumberX`, `IntervalX`, and `/N` (`Span / (NumberX - 1)`) expressions.
- First irregular move of a copy (`move` with `detach=True`) converts the Ortho link array to a Draft Point Link Array over editable `Part::Vertex` stations (`Stations` compound) and moves that station; `array_number` grows/shrinks both Ortho and Point link arrays.
- Added `ArrayMember` and `ArrayAssembly` adapters in `worker/model.py` backed by transactional `SSMembers` JSON on the array object, keeping stable `BodyId`s through pick, move, detach, Make Unique, hide, delete, source promotion, mirroring, renaming, and undo/redo.
- Added evaluated world-shape STEP export (`write_step`) and `drawing_sources` (for TechDraw) in `worker/export.py` and wired `session.py:write_views` to include Draft Link Arrays; updated `update_old_files.py` (`--partdesign`) so legacy `App::Placement` array files replay into Draft Link Arrays (verified on `04_Napkin_Drawings/morror array holes.FCStd`).
- Added `worker/test_draft_arrays.py` (24/24) covering the row-of-8 scenario (move copy 3 off row, count to 5, Make Unique copy 2, undo each step), Ortho & Point STEP bounds, TechDraw 4-view SVGs, FreeCAD 1.1.4 reopen with readable labels, row of 40 object count, multi-Body `App::Part` component row, and old-file converter.
- Verified with `tools/TEST_YOUR_CODE_FAST.sh`: parse passed, all 36 headless feature suites passed (0 failed, including `SCENARIO TESTS: 1687 passed, 0 failed`, `DRAFT ARRAYS TESTS: 24 passed, 0 failed`), and `QUICK 662 passed, 0 failed`. No wire protocol fields changed, so `PROTOCOL_VERSION` and `docs/protocol.md` were not bumped.
- Changed from the brief: updated mechanical call sites and pinned tests outside Touches (P73) in `worker/deletion.py` (keep live Draft arrays out of `remove_unneeded`, delegate `ArrayMember` deletes), `worker/visibility.py` (sync `VisibilityList` inside `Model.apply()`'s transaction so undo stays untouched), `worker/object_properties.py` (`PropertyVectorDistance`, Draft array panel values and `related`), `worker/naming.py` (default `<label> row` title, repeated-rename transaction on `arr.Label2`), `worker/plane_fit.py` (`ArrayMember` in `_def`/`_target_frame`/`_held_shape`), `worker/push.py` (`ArrayAssembly` board addition), `worker/session.py` (`drawing_sources` in `write_views`), `worker/update_old_files.py` (detect legacy `App::Placement` arrays in `_doc_needs_partdesign`), and `viewport/tests/quick/linked.gd` + `viewport/tests/quick/properties.gd` (pinning the pre-H317 detach-on-move behavior).
- Result: 13 objects for a row of 40 (constant O(1) vs ~190 previously); member identity needed care in three places: (1) syncing `VisibilityList` via `setElementVisible()` inside `Model.apply()`'s transaction rather than post-sync `show_as_hidden()` (since FreeCAD records `VisibilityList` in undo history, whereas `UndoMode=0` clears the stack), (2) guarding live Draft Link Arrays in `deletion.py:_removable()` so deleting a Made-Unique copy doesn't auto-delete the array, and (3) tracking station vertex names + `SSMirrorOf` links across Ortho→Point conversion so mirrors, multi-Body component stations, and repeated renames stay bound to the right member.
