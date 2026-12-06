### H316 — PartDesign boards: each board a Body (step 1 of the native structure)

Author: Claude (integrator) | Date: 2026-12-06 | Status: answered | For: large

Item: T255 | Builds on: H314

References: A54 (William, 2026-12-06, on H314's trial: each board is a PartDesign Body, rows are Draft link arrays; he
prefers PartDesign as 'lower burden intellectually on the user'), A53 (a pulled shape is a Pad in the board's Body; ⌥
makes a separate Body in a component), A52 (stacking: outside on the row, inside on the definition), I95 (solid
tools), A03 (geometric references; every sketch placed by Placement, never attached to a generated face), A22b and
Q18 (one boolean per run), G02 (the file stays a real, editable FreeCAD model). docs/spikes/t254/README.md is the
evidence and the plan: read it first, and reuse structures.py, features.py and edits.py where they fit. Breaking
changes are fine (William, 2026-12-06): old files are converted once from their journals (or remade); keep the old reader
until the converter is verified.

Today: a board is an App::Part holding Part::Plane or a sketch → Part::Extrusion → one Part::Cut / Part::Fuse per
run, with a Tip (A22c). docs/spikes/t254/README.md "Napkin changes and order", step 1, lists what changes.

Reading path: docs/spikes/t254/README.md (all), structures.py, features.py; worker/CLAUDE.md; worker/model.py,
worker/push.py, worker/native.py (or wherever a board's features are made), worker/object_properties.py,
worker/paint.py, worker/session.py (save, open), worker/update_old_files.py (A43's updater).

Touches: worker/model.py, worker/push.py, worker/object_properties.py, worker/paint.py, worker/session.py,
worker/update_old_files.py, worker tests and worker/scenario/ files, tests/reference/ if suites' saved output changes,
worker/CLAUDE.md, docs/protocol.md, viewport/main.gd (PROTOCOL_VERSION), worker/serve.py (PROTOCOL_VERSION),
worker/test_link_composite.py (pins it).

Request:
1. A new board is a PartDesign Body: a sketch placed by Placement in the Body's frame (no face attachment), a Pad;
   pushes and cuts on it add Pads and Pockets (several profiles of one run in one sketch, as A22b's one boolean per
   run). Body.AllowCompound false. The Body's Tip is the board's solid; Napkin's ids, material, grain and other
   properties live on the Body.
2. A53's two pull modes: the default adds a Pad to the board's Body; ⌥ makes a separate Body, both in one App::Part
   component.
3. Readable labels: "Board 3", "Board 3 sketch", "Push", "Cut", "Hole run" (T178, I42), keeping Napkin's ids in
   properties.
4. Property editing (sizes, lengths) drives the sketch constraints and Pad/Pocket lengths natively.
5. Old files: the converter replays a journal into a sibling temporary file, compares solid occupancy and ids with
   the old geometry, and replaces the file only when they match (README "Old files"). Files with an outside-edit
   floor or no journal are left as they are, saying so. Keep the old reader working until then.
6. Arrays, mirrors, plane fits and linked cuts are steps 2-4: keep them working on the old structure path if you
   can, else say exactly what breaks until they land.

Checks: scenario files and the recorded suites rebuild with the same volumes and ids; a new board, a pushed pocket,
a 48-hole run (one Pocket) and a default pull (two Pads in one Body) save and reopen in FreeCAD 1.1.4 with readable
labels; the converter turns 04_Napkin_Drawings/'Array example.FCStd' copied into scratch/ into the new form with
the same solids (don't touch William's originals). Gate passes.

Result line: what still runs on the old path; the converter's result on William's files (copies).

Kind: feature

Response (Gemini, 2026-12-06):
- Implemented PartDesign Bodies (`PartDesign::Body`, `AllowCompound = False`) for all new boards in `worker/model.py` and `worker/push.py`:
  - Placed `Sketcher::SketchObject` profiles (no generated-face attachment, A03) with named `Length`/`Width` constraints on rectangles, adopted circle/polygon sketches, and wire-projected face/region profiles.
  - Native `PartDesign::Pad` and `PartDesign::Pocket` features (through-cuts use `Type = ThroughAll` with `SideType = Symmetric`; pocket-floor ties drive `Pocket.Length` via expression), with consecutive coplanar same-depth non-overlapping cuts combined into one `Pocket` / sketch (`Hole run`, tracking per-op geometry slices in `SSOpRanges`).
  - Readable labels (`Board N`, `Board N sketch`, `Push`, `Cut`, `Hole run`, T178/I42) with Napkin IDs, material, grain, and visibility properties on the Body (`worker/paint.py` sets `ShapeMaterial` on both Body and Tip).
  - A53 pull modes: default face pull (`push_pull`, `d > 0`) adds a `PartDesign::Pad` to the board's Body; ⌥ pull (`new_board` with `group`) creates a separate `PartDesign::Body` and places both in one `App::Part` component.
- Updated `worker/object_properties.py` so `inspect` and `property_edit` drive `Constraints.Length`, `Constraints.Width`, `Constraints.Radius`, `Placement.Spin`, and `Pad`/`Pocket` `Length` natively (with expression visibility and clearing).
- Added `convert_to_partdesign` and `--partdesign` to `worker/update_old_files.py`: replays an old `App::Part` file's journal into a sibling temp `.FCStd`, reopens and compares board IDs and bidirectional solid occupancy, atomically replaces only on match, and leaves files with an outside-edit floor or no journal untouched with a warning. Legacy `App::Part` boards remain readable and editable.
- Added `worker/test_partdesign_bodies.py` (18 checks covering Bodies, 48-hole run, undo, save/reopen labels, both A53 pull modes, native property edits, and converter checks on copies of William's files + floored/no-journal rejections).
- No wire protocol fields changed, so `PROTOCOL_VERSION` and `docs/protocol.md` did not need a bump.
- Verification: `tools/TEST_YOUR_CODE_FAST.sh` passed completely (parse 20 s, all 6 viewport quick lanes: 636 passed / 0 failed, all 34 headless feature suites including `SCENARIO TESTS: 1639 passed, 0 failed`, `PARTDESIGN BODIES TESTS: 18 passed, 0 failed`, `LINK COMPOSITE TESTS: 129 passed, 0 failed`, `PROPERTY TESTS: 105 passed, 0 failed`, `NATIVE TESTS: 90 passed, 0 failed`, `UPDATE OLD FILES TESTS: 37 passed, 0 failed`, `RUN TESTS: 13 passed, 0 failed`).

Changed from the brief (P73 mechanical call sites and tests pinning old feature types):
- `worker/move.py`: accept `PartDesign::Body` in `op_make_component`, `as_component`, `copy_body`; support `PartDesign::Pocket` (`PartDesign::LinearPattern` / `SSOpRanges`) in `cutter_of` and `move_cut`.
- `worker/plane_fit.py`: accept `PartDesign::Body` and `PartDesign::Pad` in `_def`, `_target_frame`, `_held_shape`, `stock`, `_source_frame_and_profile`, `resize_face`, `_restore`, and use `PartDesign::FeaturePython` for `PlaneFit` inside a Body until H318 lands native datums.
- `worker/export.py`: support `PartDesign::Body` in `shape_key` and `PartDesign::Pocket` / `PartDesign::LinearPattern` / `SSOpRanges` in `cuts_of`.
- `worker/naming.py`: recognize `rect-profile` sketches and `PartDesign::Pad`/`Pocket` in `_profile` and `_board_geometry`.
- `worker/assembly.py`: support `PartDesign::Body` and rect-profile sketches in `_base_drawing` and `rebase_at_corner`.
- `viewport/property_panel.gd`: surface `Constraints.*` fields alongside primary native dimensions in `_show_feature`.
- `viewport/tests/quick/properties.gd`, `viewport/tests/quick/push.gd`: accept `Sketcher::SketchObject` (`Constraints.Length`) and `PartDesign::Pocket` (`Length`) alongside legacy `Part::Plane`/`Part::Extrusion`.

Result: Arrays (App::Placement holders + App::Link per copy), whole-board mirrors (Part::Mirroring + mirror-input compound), and plane fits (PartDesign::FeaturePython PlaneFit inside Body) keep working on the existing structure paths until steps 2-4 (H317, H308, H318) land; hole arrays on PartDesign Bodies already use native PartDesign::LinearPattern. Converter (`tools/UPDATE_OLD_FILES.py --partdesign`) on copies of 04_Napkin_Drawings/: `Array example.FCStd` and `morror array holes.FCStd` both converted cleanly to PartDesign Bodies with matching board IDs and solid occupancy after save/reopen; the 3 plain FreeCAD files (no journal) and a simulated outside-edit floor copy were left untouched with warnings; originals untouched.
