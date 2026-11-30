# T184: the document is the only thing that adds to the op list (draft)

Nothing you see changes. What changes is where the rules live.

## Today: four doors into the op list

| Who | Adds | Where |
|---|---|---|
| document | undo/redo, worker replies | `viewport/document.gd:483` |
| drawing tools | everything drawn | `viewport/tool_context.gd:240` (also runs the push filter) |
| selection | hide, delete, make unique, detach, make assembly | `viewport/selection.gd:273, 327, 344, 353` |
| properties panel | property edit, fit, unfit | `viewport/main.gd:682` |

Each makes its own ID, appends, and syncs its own way.

## After: one door

```gdscript
# document.gd
func add_op(type: String, fields: Dictionary, sync_now := true) -> Dictionary:
    var op := fields.duplicate(true)
    op["type"] = type
    op["id"] = next_id(PREFIX.get(type, type.left(2)))
    # check against tests/op_contracts.json (the same contract the worker checks)
    # note which bodies it touches (for component history later)
    ops.append(op)
    op_added.emit(op)
    if sync_now: sync()
    return op
```

- `selection.gd`: `doc.add_op("hide", {"targets": t, "hidden": h})`, etc.
- `tool_context.gd` `append()`: runs the push filter, then `doc.add_op(..., false)` (tools draw first, then sync).
- `main.gd` property edits: `doc.add_op(kind, change)`.
- A check (in `tools/check_architecture.py` or its own test) refuses `ops.append`, `ops.insert`, `ops = ...`
  on a document's ops anywhere but `document.gd`.

## Checks
- each former door still adds the same op (same type, fields, ID prefix); undo/redo unchanged
- the push filter still runs for push_pull / new_board / resize_stock
- the architecture check fails on a planted `doc.ops.append(...)` in another file

Queued after the 2026-11-29 mutation run.
