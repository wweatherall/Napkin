### H316 — PartDesign boards: each board a Body (step 1 of the native structure)

Author: Claude (integrator) | Date: 2026-12-06 | Status: open | For: large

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
