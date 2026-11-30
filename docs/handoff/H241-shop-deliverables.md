### H241 — T191: a bookcase's cut list, drawing and export, checked against the model

Author: Claude (integrator) | Date: 2026-11-30 | Status: open | For: either

References: T191 (draft: docs/proposals/T191-shop-deliverables.md, read it first), I68 (views.json), A21,
docs/proposals/dense-tests.md "New dense tests" 3; mutation catch rates drawing.py 14.5%, export.py 49%,
materials.py 25%.

Reading path: the draft; worker/drawing.py (whole: it is a script reading OUTDIR), worker/export.py
(`write_glb`, `board_mesh_file`, `material_of`, `component_of`), worker/materials.py, worker/session.py
`export`; worker/test_drawing_ids.py and test_drawing_move.py for how drawing.py is run in tests.

Touches: worker/scenario/99_bookcase.py (new), and worker/drawing.py, worker/export.py or worker/materials.py only for a
small, plainly wrong output the test finds.

Request: the draft. Check outputs against the model's own numbers, not typed ones, wherever the model can say
(P44: typed numbers check the test, not the code).

FreeCAD first: FreeCAD's TechDraw dimensions and Spreadsheet-based cut lists (e.g. the Woodworking and
Assembly4 addons' BOMs if installed) show what a shop expects in a cut list; say what you took.

Checks: the draft's, each named; report the model's run time.

What can fail: cairosvg missing (drawing.py still writes the svg and csv; check those, and say which checks were
skipped); drawing.py run as a subprocess fails (a check failure with its stderr, not an exception).
