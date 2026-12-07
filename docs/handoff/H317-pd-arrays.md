### H317 — Native rows: Draft link arrays of Bodies and components (step 2)

Author: Claude (integrator) | Date: 2026-12-06 | Status: open | For: large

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
