### H242 — T192: a contract for every op type (move, mirror, push_pull, fit, property_edit)

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: either

References: T192 (draft: docs/proposals/T192-contracts-for-every-op.md, read it first), T185, T189 (H239), I76,
T84. William, 2026-11-30: "Should that be part of our contracts as well?"

Reading path: the draft; worker/op_contracts.py (how CONTRACT dicts are collected and validated); one existing
contract (worker/arc.py, worker/push.py); the five handlers (`op_move` worker/move.py, `op_mirror`
worker/mirror.py, `op_push_pull` worker/push.py, `op_fit` and `op_property_edit` worker/model.py);
worker/field_audit.py; H239's worker/scenario/moved.py and 99_moved.py once merged.

Touches: worker/move.py, worker/mirror.py, worker/push.py, worker/model.py, worker/op_contracts.py,
tests/op_contracts.json, worker/test_op_contracts.py, worker/scenario/moved.py (new, from H239), worker/scenario/99_moved.py (new, from H239).

Request: the draft's four changes. A contract says what a handler already accepts (P44: it's there to refuse
malformed ops at the door, not to change behaviour): if a field's real use is wider than it looks, the contract
follows the use and the response says so.

FreeCAD first: Base.Placement / Base.Rotation (axis and angle, or quaternion) is the reference for the Rotation
kind; copy its conventions (degrees, right-hand rule).

Checks: the draft's, each named.

What can fail: an old saved file sends a field shape the new contract refuses (run update_old_files' corpus and
the scenarios; a refusal there is a contract bug); field_audit shows a field read conditionally (mark it not
required, with its condition in the response).

Architecture: `worker/op_contracts.py` validates the fields of all 21 Model handlers from their contract declarations. It defines Rotation as a unit axis, right-hand degrees and a world-space center.
Architecture: `worker/scenario/moved.py` uses the generated contract kinds and FreeCAD matrices to transform scenario geometry. Reflections reverse the Rotation angle.

#### Response — Claude (claude-teak-1130-081205), 2026-11-30

Branch codex/h242-contracts-for-every-op, commit 9189f8a. Codex wrote all of it and ran out of credits before
responding. I read the diff against the brief, checked what the window and the old-file updater send against the new
shapes, reran the gate and changed no code.

Verified: GATE PASS on 9189f8a (full scope, QUICK 525/0, 0 known failures). The draft's checks are in
worker/test_op_contracts.py and worker/scenario/99_moved.py: `op contracts: every handler in Model.HANDLERS has a
contract` (all 21), the per-op refusals, `op contracts: Rotation kind: ...` (right-hand degrees checked against
App.Placement; a mirror flips the angle) and `moved: <T>: move and mirror agree`.

Where the contract follows real use, not the draft:
- `move`: a zero vector is refused only for a cutter move; board and drawing moves accept it, as before.
  `targets` is required only without `cut`. `groups` values are one id or a list.
- `push_pull`: `body`, `edge_fit` and `resize_stock` accept anything, since the handler only refuses them when
  truthy; `to_face` may be null; `distance` may be a numeric string.
- `property_edit`: `value` accepts any type (the handler converts it to text); `expected` may be null. An unknown
  `mode` is reported before any missing field, keeping the old message for pre-H199 fit edits.
- `move` and `push_pull`: `note` is allowed and ignored (saved examples carry it).

Messages changed: refusals now made at the door name the op (`push_pull: distance is zero`).

Changed from the brief: also viewport/test_document.gd (builds sample ops for the new kinds), docs/protocol.md and
docs/op-contracts.md (the message table and kinds table), tests/scenario_cost.json (99_moved changed).

Result: 9189f8a; gate pass, QUICK 525/0; every op type now has a contract, plus the Rotation kind.
