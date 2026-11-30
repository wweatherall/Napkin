### H235 — T185: op contracts check what's inside planes, face references and directions

Author: Claude (integrator) | Date: 2026-11-29 | Status: open | For: either

References: T185 (draft: docs/proposals/T185-contract-kinds.md, read it first: it lists the kinds, the rules and the
refusals to test), A03 (faces by geometry), docs/op-contracts.md. William, 2026-11-29: "we can add checking for
planes, face references and direction to our op contracts."

Today: `worker/op_contracts.py` `_check_kind` knows numbers, strings, bools and number lists; any other kind
(`Plane`, `Target`, `FitSpec`) falls through to "is it a dict?", so `{}` passes as a plane. Real planes come as
`{"normal": [...], "origin": [...]}` or `{"on": {"body", "normal", "point"}}` (see worker/scenario/).

Reading path: the draft; worker/op_contracts.py (`validate`, `_check_kind`, how contracts are collected from the
handlers); tests/op_contracts.json; worker/test_op_contracts.py; docs/op-contracts.md; where the worker reads a plane
and a face reference (grep `"on"` and `"normal"` in worker/common.py and worker/model.py).

FreeCAD first: FreeCAD's own plane handling (Draft `WorkingPlane.py` in
/Applications/FreeCAD.app/Contents/Resources/Mod/Draft/) shows which plane values it accepts; say what you took.

Touches: worker/op_contracts.py, worker/test_op_contracts.py, tests/op_contracts.json, docs/op-contracts.md.

Request: the kinds `Direction`, `UnitDirection`, `Point`, `FaceRef`, `Plane` and `Target` are checked inside, each
rule written once, as the draft says. A refusal names the op and the path to the field
(`resize_stock: target.face.normal must have length 1`). The op-level rule for `rect.x` (a direction lying in the
plane) is checked too. `FitSpec` may stay "an object" if its shape isn't settled; say so.

Checks: every refusal in the draft's examples, each as a named check; every op in worker/scenario/ still passes
(no false refusals); a unit-length tolerance chosen from what the viewport really sends (measure it from the
scenarios and a quick-test run; say the number in the response).

What can fail: an op the viewport already sends that the new rules refuse (a normal off unit length by float error,
an extra field nobody listed). Find them before tightening; a rule that would refuse real ops is loosened, not the ops
changed in this job.
