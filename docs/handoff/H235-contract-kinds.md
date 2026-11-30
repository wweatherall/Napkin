### H235 — T185: op contracts check what's inside planes, face references and directions

Author: Claude (integrator) | Date: 2026-11-29 | Status: answered | For: either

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

Response — Codex, 2026-11-29: Implemented T185 on `codex/h235-contract-kinds` at `2a51dc3`. Geometry kinds validate before the handler and report the op type and nested path. The four requested refusals also pass through `Model.apply` with the rejected op ID and no new objects. `FitSpec` keeps its object-level contract and handler checks. No decision IDs added.

From FreeCAD: Draft's `WorkingPlane.py:align_to_point_and_axis` rejects a near-zero axis and normalizes it before constructing the plane. `align_to_face` first requires a planar face. The contract checks finite, nonzero vectors before that native geometry work. The scenario's tilted circle uses `(1, 1, 1)` and verifies the native cylinder volume.

The baseline capture covered 1,069 scenario and 460 viewport-worker op validations. The largest viewport unit-length error was 0.000358936 from `[0.267, 0.535, 0.802]`. The scenario's largest error among unit-direction fields was 4.26e-8. A tolerance of 0.001 covers the viewport's three-decimal rounding bound of about 0.000866. The three viewport `rect.x` samples all had a normalized dot of zero. An exact direction perpendicular to the unrounded oblique normal produces a dot of 0.000447053 after the same rounding.

Changed from the brief: Free-plane axes accept any finite nonzero direction and both plane forms retain the documented optional `xdir`. The tilted-circle scenario and viewport quick test rely on those existing forms. The geometry kinds accept in-memory Python vector tuples as well as JSON arrays, as used by the same scenario.
Changed from the brief: `Target` also accepts a region paired with either one face or one profile. Existing scenario and viewport ops use those forms.
Changed from the brief: `UnitDirection` uses 0.001. The rectangle's normalized dot limit is 0.001 for rounded oblique normals and 1e-6 otherwise, preserving the unrounded first edge sent by the viewport.

The first gate run had viewport gesture failures and a mutation-runner fixture failure. The same commit passed on retry. Generated contract JSON and protocol-map checks passed.

Result: 2a51dc3; full merge gate passed on retry (215 op contract checks, 722 scenario checks, 525 viewport quick checks, 0 known failures); nested geometry op contracts validate before FreeCAD handlers
