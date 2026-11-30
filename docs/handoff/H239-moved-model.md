### H239 — T189: the same model, moved, turned and mirrored, gives the same answers

Author: Claude (integrator) | Date: 2026-11-30 | Status: open | For: either

References: T189 (draft: docs/proposals/T189-moved-model.md, read it first), T185 (contract kinds), A03 (faces by
geometry), docs/proposals/dense-tests.md "New dense tests" 1.

Reading path: the draft; tests/op_contracts.json and worker/test_op_contracts.py (T185's kinds); worker/scenario/
context.py (`snap`, `diff`, `face`, `on_rect`, `Scenario.step`; read only, T190 changes it next);
worker/scenario/40_mirror_move.py and 99_assembly_rows.py for op shapes.

Touches: tests/op_contracts.json, worker/test_op_contracts.py, worker/scenario/moved.py (new),
worker/scenario/99_moved.py (new).

Request: the three changes in the draft. The transform reads each field's kind from the contract so that a new
op needs no new code here (P44: that's what it's for; a per-op table would defeat it). Findings are expected
(the draft's two): report each with the op and the transform that showed it.

FreeCAD first: FreeCAD's Placement (Base.Placement, Matrix.multiply/multVec) is the reference for applying a
turn or mirror to points versus directions; use it rather than hand-rolled matrices.

Checks: the draft's, each named.

What can fail: a refused op in the moved build (a check failure naming the op and T, not an exception); a
transform that leaves a direction non-unit (normalise, and the T185 contract check would catch it).
