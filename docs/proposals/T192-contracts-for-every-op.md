# T192: a contract for every op type (draft)

William, 2026-11-30, on T189: "Wait, do we have rotation in our fields required? Should that be part of our
contracts as well?"

## What we found
- **No op takes a rotation today.** There is no Rotate tool. Boards get their orientation from where they're
  drawn (the plane), from a mirror, or from a fit; move keeps a board's rotation and changes only its position
  (worker/move.py builds `App.Placement(base + step, obj.Placement.Rotation)`). I76 (fits follow a rotated target)
  and T84 (rotated rectangles) are the only rotation rulings, and T165 (William's fit user test) asks to try
  rotations.
- **Five of the 21 op types have no contract:** `fit`, `property_edit` (worker/model.py), `mirror`
  (worker/mirror.py), `move` (worker/move.py), `push_pull` (worker/push.py). They are the geometric ones:
  `vector`, `plane`, `distance`, `to_face`, `through`, `edge_fit`, `copy`, `count`, `divide` go through
  unchecked, and T189's moved-model test can't move them (it transforms by contract kind).

## What changes
1. A CONTRACT for each of the five, in its handler module (as arc.py, push.py's others), collected into
   tests/op_contracts.json; every field the handler reads is named (test_field_audit's records help), with the
   T185 kinds and T189's Point / Direction / plane-local kinds for vectors.
2. test_op_contracts.py: `op contracts: every handler in Model.HANDLERS has a contract` (so this can't drift
   again).
3. worker/scenario/99_moved.py (T189) extended: the piece includes a move (with copies) and a mirror, and the
   moved-model comparisons cover them.
4. **A Rotation kind, defined now, used when a rotate op exists:** `{"axis": UnitDirection, "angle": number
   (degrees)}` about a Point `center`; checked like the others (unit axis, finite angle). Under T189's
   transforms: the axis turns like a direction, the center like a point, and a mirror flips the angle's sign.
   Recorded in the contract kinds table and test_op_contracts' kind tests, with no op using it yet.

## Checks
- `op contracts: every handler in Model.HANDLERS has a contract`.
- Per new contract, refusals in T185's style: e.g. `move: zero vector refused`, `mirror: plane with no normal
  refused`, `push_pull: to_face that isn't a face ref refused`.
- `moved: <T>: move and mirror agree`.
- `op contracts: Rotation kind: non-unit axis refused; mirror flips the angle`.
- Every existing scenario and saved model still passes its contracts (a contract that refuses an op real
  models send is wrong, not the model: report it).
