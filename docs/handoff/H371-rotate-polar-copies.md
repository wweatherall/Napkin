### H371 — Rotate's polar copies: `5x` and `/5` over a typed angle

Author: Claude (integrator) | Date: 2026-12-08 | Status: answered | For: medium

Item: T297
Completes: T297

References: docs/proposals/T294-T297-four-features.md ("T297 Rotate"); probes/H358-four-features/t297_rotate.py (cases
D: PartDesign::PolarPattern in one Body, and Draft PolarArray of Link copies, both editable); A55, A56 (Napkin's linear
rows: a LinearPattern in a single-Body row, Link arrays for components); Move's `5x` / `/5` (`move_tool.gd`
`parse_array_count`, `_move_offsets`).

Today: after H370 the Rotate tool turns or copies once (op `rotate`, `copy`). Move makes linear rows with `5x`
(repeat the vector) and `/5` (divide it) after a copy.

Reading path: H370's rotate tool and op; move_tool.gd `parse_array_count`, `typed`, `_move_offsets`; worker/rows.py
(how a linear row is registered and edited); worker/move.py's row creation.

Touches: viewport/tools/rotate_tool.gd (new, from H370), worker/rotate.py (new, from H370; or where H370 put the op), worker/rows.py, worker/protocol_spec.py,
docs/protocol.md, worker/serve.py and viewport/main.gd (PROTOCOL_VERSION), worker/test_op_contracts.py,
tests/op_creations.json, worker/scenario/99_rotate.py (new, from H370), viewport/tests/quick/rotate.gd (new, from H370), worker/test_link_composite.py, viewport/property_panel.gd
(only if a polar row's Number and Angle show there as a linear row's do).

Request: after an Option-copy turn, typing `5x` makes 5 copies each turned by the angle again, `/5` puts 5 copies
evenly within it (as Move's rows); the draft shows them at once. `count` and `divide` on `rotate`. FreeCAD: a single
board becomes a `PartDesign::PolarPattern` in its Body (as A56 makes a LinearPattern), a component or assembly a Draft
`PolarArray` of Links; Number and Angle stay editable in FreeCAD and, where linear rows show theirs, in the panel.
Overlapping copies that fuse into one solid (PolarPattern does this): refuse with the reason, or make a Link array
instead: say which in the response.
Checks: scenario (6 over 90 degrees, 4 over 360, a component's polar array, undo, reopen); quick steps for `5x` and `/5`.

What can fail:
- A polar row registered as a linear one (the row code assumes a direction): its later edit or Move must still work.
- Reopen: the copies' count and angle come back.

Result line: what FreeCAD feature each case makes.

Kind: feature
Brief effort: files_read=4 questions=0 revisions=0 full=false

Response: Implemented polar copies (`5x` and `/5`) on `rotate` (`count`, `divide`, `PROTOCOL_VERSION = 51`). Single plain boards make a `PartDesign::PolarPattern` in their Body (`SSArrayKind = "polar"`) with a `PartDesign::Line` axis; when copies overlap and fuse into one solid (`len(pp.Shape.Solids) < pp.Occurrences`), it rolls back the pattern and makes a `Draft` `PolarArray` of Links (`SSArrayKind = "polar_link"`) instead. Components (`App::Link` and `App::Part` components) make a `Draft` `PolarArray` of Links (`SSArrayKind = "polar_link"`), and plain `App::DocumentObjectGroup` assemblies copy and turn each station into its own new assembly. `Number` (`array_number`) and `Angle` stay editable in FreeCAD and in the Properties panel (`object_properties.py`), and `Move` moves the whole polar row. Changed from the brief (P73): `docs/dependency-map.md` regenerated, plus `worker/board_kinds.py`, `worker/model.py`, `worker/object_properties.py`, `worker/visibility.py`, `worker/export.py`, `worker/deletion.py` for `polar`/`polar_link` row kinds.
Result: Single plain board -> `PartDesign::PolarPattern` in its Body (overlapping copies -> `Draft` `PolarArray` of Links); component or `App::Link` -> `Draft` `PolarArray` of Links. `TEST_YOUR_CODE_FAST.sh` passed (QUICK 857/857 in 28.1 s, all 37 feature suites including `SCENARIO TESTS: 2092 passed, 0 failed`, `OP CONTRACTS TESTS: 421 passed, 0 failed`, `PROPERTY TESTS: 105 passed, 0 failed`).
