# T185: op contracts check planes, face references and directions (draft)

Today `worker/op_contracts.py` `_check_kind` falls through to "is it a dict?" for `Plane`, `Target` and `FitSpec`,
so `{}` passes as a plane. This job teaches it the inside of those kinds, once, for every op that uses them.

## The kinds

| Kind | Shape | Rules |
|---|---|---|
| `Direction` | `[x, y, z]` | three finite numbers, length > 1e-9 |
| `UnitDirection` | `[x, y, z]` | a Direction with length 1 (±1e-6) |
| `Point` | `[x, y, z]` | three finite numbers (mm) |
| `FaceRef` | `{body, normal, point}` | body a nonempty string; normal a UnitDirection; point a Point; nothing else |
| `Plane` | `{normal, origin}` or `{on: FaceRef}` | exactly one of the two shapes; normal a UnitDirection; nothing else |
| `Target` | `{rect}` / `{face: FaceRef}` / `{region: ...}` | exactly one; the inside checked by its kind |

Op-level rule: `rect.x`, when given, is a Direction perpendicular to the plane's normal (|x·n| < 1e-6 after
normalising). (For `{on: face}` planes, the face's normal.)

## What gets refused (examples for the checks)

- `rect` with `plane: {"normal": [0,0,0], "origin": [700,0,0]}` → `rect: plane.normal must be a nonzero direction`
- `rect` with `plane: {"norml": [0,0,1], "origin": [...]}` → `rect: plane has unknown field norml`
- `resize_stock` with `target.face: {"body": "bottom", "normal": [200,100,18], "point": [0,0,1]}` (swapped)
  → `resize_stock: target.face.normal must have length 1`
- `rect` with `x: [0,0,1]` on a plane with normal `[0,0,1]` → `rect: x must lie in the plane`
- every op in `worker/scenario/` still passes (no false refusals)

## Notes
- Messages name the op and the path to the field (`target.face.normal`), so an agent sees exactly what's wrong.
- `validate()` already runs before handlers; nothing else in the worker changes.
- Unit-length tolerance: check what the viewport sends today (`viewport/` normals come from Godot floats) before
  choosing 1e-6; loosen if real ops fail, and say so in the handoff.
- After T184 the viewport can run the same rules when an op is added (later job, not this one).
