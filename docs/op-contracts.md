# Op Contract Pilot (`circle`, H189)

Pilot report for William's decision on whether to extend per-op `CONTRACT` dicts to the remaining 18 ops and/or enforce them at runtime.

## 1. Contract shape

`worker/circle.py` defines a plain dict literal `CONTRACT` beside `CircleActions.op_circle`:

```python
CONTRACT = {
    "type": "circle",
    "fields": {
        "plane": {"required": True, "kind": "Plane"},
        "radius": {"required": True, "kind": "number", "min": 0.001},
        "center": {"required": False, "kind": "[number, number]", "default": [0, 0]},
    },
    "refers_to": ["plane.on.body"],
    "creates": ["id"],
    "tool": "viewport/tools/circle_tool.gd",
}
```

`worker/op_contracts.py` discovers every `*Actions` module (same AST scan as `Model.action_mixins()`), and collects its `CONTRACT` in memory for validation and the tests. No adjustments to the proposed `circle` dict were needed: `op_circle` reads `id`, `plane`, `radius` (`>= TOL = 0.001`), and `center` (default `[0, 0]`), and creates `RectId=id`.

## 2. Ops Covered and What Is Checked

All 21 handlers have a contract. The five added by H242 cover `move`, `mirror`, `push_pull`, `fit`
and `property_edit`. Line and arc carry `snap_start` and `snap_end` marked `viewport_only` because
the viewport uses them when registering linework. Modules with multiple handlers define `CONTRACTS`;
single-handler modules can define `CONTRACT`. Both are read with `ast` (`worker/op_contracts.py`), so each
must be a literal dict or list: no names, comprehensions or calls except `shared_fact(...)`; a value shared with the
code is written out twice (H360).

| Place | What it encodes | Checked against `CONTRACT`? |
|---|---|---|
| `worker/*.py` (`op_*`) | Required/optional fields, `min`/`max` bounds | Yes — `worker/test_op_contracts.py` (via `AuditedDict`) |
| `docs/protocol.md` (op rows) | Field names, required vs `?` | Yes — `tools/protocol_map.py --check` |
| `worker/session.py` (`creations`) | IDs owned by the op (`id`, `new_id`) | Yes — `worker/test_op_contracts.py` |
| `viewport/document.gd` (`_op_makes`, `_op_refs`) | Created IDs and referenced IDs | Yes — `viewport/test_document.gd` (via `collect_contracts()`) |
| `viewport/tools/{circle,rect,polygon,line,arc}_tool.gd` | Profile op payloads on commit | Yes — `viewport/test_tool_context.gd` |
| `viewport/appearance.gd` (`set_material`, `turn_grain`) | Appearance op payloads | Yes — `viewport/test_tool_context.gd` |
| `viewport/selection.gd` (`hide`, `delete`, `make_assembly`, `detach`, `make_unique`) | Selection op payloads | Yes — `viewport/test_selection.gd` |
| `viewport/property_panel.gd` (`unfit`) | `unfit` edit payload (`edit_requested`) | Unchecked (UI `PanelContainer`, no headless tool test) |
| `make_component` (`tool: ""`) | Internal `as_component` helper only | No viewport builder |
| `viewport/profiles.gd` (`register_rect`, `register_line`) | Draft tessellation and picking (profile ops only; board ops draw no draft) | Yes — `viewport/test_tool_context.gd` |
| `worker/scenario/99_op_registry.py` | Pins the 19 op types | Independent |

## 3. Adding a field to Circle: files touched

- **Before**: `worker/circle.py`, `docs/protocol.md`, `viewport/tools/circle_tool.gd` (plus `worker/session.py` / `viewport/document.gd` if the field is an ID or ref, and `worker/test_*.py` / `viewport/test_*.gd`). Drift between `circle.py`, `protocol.md`, `creations`, and `_op_makes`/`_op_refs` was silent.
- **After**: `worker/circle.py` (`op_circle` + `CONTRACT`), `docs/protocol.md` (checked by `tools/protocol_map.py --check`), and `viewport/tools/circle_tool.gd` (plus `session.py` / `document.gd` if an ID/ref). `test_op_contracts.py` and `test_document.gd` pick up the new field from `CONTRACT` automatically.

## 4. Mutation check results

Each defect was introduced in turn, `tests/op_contracts.json` regenerated where applicable, all three checks run, and the change reverted:

1. **Rename `radius` to `rad` in `CONTRACT`**: caught by `worker/test_op_contracts.py` (`KeyError('radius')` on required-only op) and `tools/protocol_map.py --check` (`missing ['rad'], extra ['radius']`).
2. **Drop `refers_to` from `CONTRACT`**: caught by `viewport/test_document.gd` (`_op_refs matches contract.refers_to for circle` failed).
3. **Add unread optional field `color` to `CONTRACT`**: caught by `worker/test_op_contracts.py` (`full op reads exact contract fields` failed) and `tools/protocol_map.py --check` (`missing ['color?']`).
4. **Change `min` from `0.001` to `1.0` in `CONTRACT`**: caught by `worker/test_op_contracts.py` (`radius < 1.0 (min) is rejected` failed).
5. **Remove `center` from `docs/protocol.md` `circle` row**: caught by `tools/protocol_map.py --check` (`missing ['center?']`).

`Model.apply` validates the contract before it dispatches the op. The handler still resolves references,
checks the model state and enforces geometry-dependent rules.

### Geometry field kinds (H235, H242)

| Kind | Accepted values |
|---|---|
| `Point` | Three finite numbers in model-space millimetres. |
| `Displacement` | Three finite numbers in model-space millimetres, including the zero vector. |
| `Direction` | Three finite numbers with length greater than `1e-9`. |
| `UnitDirection` | A direction whose length differs from 1 by at most `0.001`, allowing for the viewport's rounding to three decimal places. |
| `FaceRef` | `{body, normal, point}`, with a nonempty body ID, a unit direction and a point. |
| `Plane` | `{normal, origin}` or `{on: FaceRef}`. A free plane takes a direction of any valid length, which FreeCAD normalizes, and a point. Both forms accept the optional `xdir` direction. |
| `FacePlane` | `{normal, point}`, with a direction of any valid length and a point. The body is either known from the context or named separately. |
| `Rotation` | `{axis, angle, center}`, with a unit direction, a finite right-hand angle in degrees and a world-space point. Reserved for a future Rotate op. A rigid transform moves the center and turns the axis. A reflection also reverses the angle. |
| `Target` | A nonempty `rect` ID, a `face` reference, or a `region`. A region can also be paired with either source. |
| `Region` | A point list `outline`, a unit `normal`, optional `holes` as lists of points and optional `lines` as a list of string IDs. Geometry and drawing references are checked by the handler. |
| `FitSpec` | An object. The handler checks its contents. |

Geometry objects reject unknown keys. Validation messages identify the op type and the field path, for example
`resize_stock: target.face.normal must have length 1`. For rectangles, the optional `x` must be a direction
in the plane. The contract compares the normalized dot product to `1e-6`, or `0.001` for oblique normals
rounded to three decimal places because the viewport sends the first edge unrounded. On an attached plane
the check uses the referenced face's normal.

## 5. Conditional fields

A move requires `targets` unless it specifies a `cut` with a body and cutter op ID. Cut moves require a
nonzero displacement. Board and drawing moves accept zero. A drawing-only move skips `selection`.
Move's assembly copy destinations accept either one ID or a list of IDs. Replace-mode Mirror keeps the
target ID and ignores `group`.

Push/Pull's `to_face` is a face plane in the target board context. The handler uses it on negative cuts
without `through` to find a pocket floor. Model-dependent checks (including whether the floor can be tied
or a fit axis is supported by the source stock) stay in the handlers.
