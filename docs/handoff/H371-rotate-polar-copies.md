### H371 — Rotate's polar copies: `5x` and `/5` over a typed angle

Author: Claude (integrator) | Date: 2026-12-08 | Status: queued (after H370) | For: medium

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
