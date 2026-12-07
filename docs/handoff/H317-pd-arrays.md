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

Update (William, 2026-12-06, A56; supersedes item 1 and the integrator's Option A answer): William made three FreeCAD
files to show the representation: 04_Napkin_Drawings/Standard array.FCStd, nudged array.FCStd, dislocated array.FCStd.
Open them first. A row of one board is a PartDesign::LinearPattern in the board's Body (Mode Spacing for Nx, Extent for
/N), not a Draft link array; a nudge along the row is the pattern's per-gap Spacings (nudged array: [-1, -1, 50, 150]).
Deleting a middle copy: count - 1 and merge the two gaps in Spacings, nothing else moves. Rotating or Make Unique: the
same spacing change takes it out of the pattern, and a unique board (its own Body) goes in its former place. Cuts made
from outside the array land on the one copy (after the pattern); made inside the entered array they apply to all
copies (patterned). Moved on one of the other two axes, the row becomes a Draft PointArray of the Body (Body hidden;
Base the Body, not the Pad as in his sketch file), Draft Points in a group, the points' X calculated from a common
spacing value by expressions (point i at i x spacing, a nudged one plus its nudge), a dislocated point keeping its own
X/Y/Z; the old slot keeps the dashed ghost (A55). A component's row (several Bodies) stays a Draft link array (A54).
Keep the branch's Body, component, identity, export and converter work; drop the hidden-slot nudge link (Option A).
Checks to add: each of the cases above against William's files' structure (object types, Mode, Spacings), and that
undo of each is one step.

Response:
Implemented A56 (and all return-note items) on `gemini/h317-pd-arrays` (merged `main` at `cad7744d`, implementation at `68544ed9`):

- **Single-board rows (`PartDesign::LinearPattern`, A56):** A row of one board is a native `PartDesign::LinearPattern` inside the board's `PartDesign::Body` (`AllowCompound = True`, `TransformMode = "Whole shape"`, `Mode = Spacing` (1) for `Nx` and `Mode = Extent` (0) for `/N`, `Occurrences`, and per-gap `Spacings`), matching `04_Napkin_Drawings/Standard array.FCStd`. Diagonal rows use a hidden `PartDesign::Line` datum axis inside the Body.
- **Along-axis nudge (`Spacings`, A56):** Dropped Option A's hidden-slot `App::Link`. Nudging a copy along the row updates `LinearPattern.Spacings` directly (e.g. `[-1.0, -1.0, 50.0, 150.0]`, matching `nudged array.FCStd`) with zero extra objects. Restored the `99_holder_placements.py` axial-nudge checks (`axial move keeps its slot and reports one signed nudge`, `changing the gap retains the nudge in millimetres`).
- **Delete middle copy & Make Unique (A56):** Deleting a middle copy decrements `Occurrences` and merges the two adjacent gaps in `Spacings` so no other copy moves. Make Unique applies the same spacing merge to remove the slot from the pattern and places a cloned standalone `PartDesign::Body` (bound to follow the row's placement) at its former location.
- **Cuts inside vs outside (A56):** Cuts made inside an entered array insert `PartDesign::Pocket` before `LinearPattern` (`body.Tip` stays `LinearPattern`, cutting all copies); cuts made outside (`after_pattern=True`) land after `LinearPattern` (cutting only the targeted copy).
- **Off-axis move -> Draft `PointArray` + `VarSet` `IntervalX` + dashed ghost (A55/A56):** Moving a copy on one of the other two axes converts `LinearPattern` to a Draft Point Link Array (`Base = Body`, Body hidden, `AllowCompound = False`) with `Draft.make_point` stations in a `Part::Compound` (`Stations`). Regular and axially-nudged stations compute their X/Y/Z from an upstream `App::VarSet` (`RowSpacing`, property `IntervalX`, linked by `PointArray.SSSpacing`) via native FreeCAD expressions (avoiding a PointArray-to-station DAG cycle), while dislocated stations keep plain numeric `X/Y/Z`. Its former slot keeps the dashed ghost (`empty_slots`). Verified in `99_edit_composite.py` (saved with the moved station; editing `SSSpacing.IntervalX` in FreeCAD moves regular stations while the moved station keeps its place) and `viewport/tests/quick/linked.gd` (real off-axis `move` leaving the vacated slot ghost).
- **Component rows (A54/A56):** A row of an `App::Part` component stays a Draft Ortho Link Array of the `App::Part`, converting to a Draft Point Link Array on an off-axis move.
- **Return note item (3) (`viewport/tests/quick/properties.gd`):** The `not _input_of(panel, "position.y").has_node("dashed")` check no longer applies under A55/A56 because typing `position.y = 250` on copy `b2` no longer detaches `b2` from the row — it converts the row to a Draft `PointArray` and keeps `b2` in the row as a station whose world position still follows the row's placement, so the `"dashed"` row-driven indicator stays present.
- **Return note item (5):** Renamed I32 detach check titles to A55/A56.
- **Exports, converter & checks:** Evaluated world-shape STEP export (`worker/export.py`), TechDraw (`drawing_sources`), and `worker/update_old_files.py --partdesign` verified. `worker/test_draft_arrays.py` covers all A56 cases against William's 3 reference files (Standard, nudged, dislocated, delete middle, Make Unique, inside/outside cuts, `/N` Extent, component row, row of 8 + STEP + TechDraw + FreeCAD 1.1.4 reopen + row of 40) with 1-step undo verified for each.
- **Scope/update answers quoted:**
  - Integrator scope answer: *"William has decided (ruling A56). Merge main, then read the Update paragraph in docs/handoff/H317-pd-arrays.md and his three files in 04_Napkin_Drawings (Standard array, nudged array, dislocated array). In short: a row of one board is a PartDesign LinearPattern in its Body, a nudge is the pattern's Spacings, and only an off-axis move makes it a Draft PointArray whose points' X come from one spacing value. Drop the hidden-slot nudge link; keep the rest of your work."*
- **Changed from the brief (P73 mechanical consequences):** `worker/deletion.py` (exclude live arrays and `pattern-host` Bodies from auto-removal when deleting a unique copy; promote survivors), `worker/visibility.py` (transactional `setElementVisible` / `SSHidden` sync inside `Model.apply()`), `worker/object_properties.py` (inspect/edit `LinearPattern` `Offset`/`Length`/`Occurrences`/`Spacings`, `PointArray` `SSSpacing.IntervalX`, and `ArrayMember` properties), `worker/naming.py` (`LinearPattern` / `Draft` array labels), `worker/plane_fit.py` (`LinearPattern` / `ArrayMember` family lookup), `worker/push.py` (insert inside-array `Pad`/`Pocket` before `LinearPattern`), `worker/session.py` (sync visibility & `empty_slots`), `worker/update_old_files.py` (recognize `LinearPattern` / Draft array rows on replay), `viewport/tests/quick/linked.gd` and `viewport/tests/quick/properties.gd` (updated assertions for A55/A56 station-in-row semantics).

Result: 68544ed9; `tools/TEST_YOUR_CODE_FAST.sh --full` passed (parse + 36 feature suites including `DRAFT ARRAYS TESTS: 37 passed, 0 failed` and `SCENARIO TESTS: 1688 passed, 0 failed` + 6 viewport quick lanes `QUICK 666 passed, 0 failed`, 0 failed); `row_of_40_objects=13` (O(1) document objects for a 40-board row via `PartDesign::LinearPattern`); member identity kept stable via `SSMemberMap` (`id`, `label`, `hidden`, `index`, `nudge`, `pulled_from`, `parts`) wrapped by `ArrayMember` / `ArrayAssembly` adapters, with transactional `VisibilityList` sync inside `Model.apply()` so undo stays 1-step and `definition()` unwrapping features to their host `PartDesign::Body` for mirrors and cuts.
