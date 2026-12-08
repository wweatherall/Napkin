### H375 — To a point: a Push/Pull variant that tapers a drawing to an apex

Author: Claude (integrator) | Date: 2026-12-08 | Status: queued (after H374) | For: medium

Item: T294
Completes: T294

References: docs/proposals/T294-T297-four-features.md ("T294 To a point"; William: both ways, a free apex and a "locked
on" one that snaps to a vertex, an edge or the profile's centre); probes/H358-four-features/t294_point.py and .out.txt
(Additive and Subtractive Loft to a point-only placed sketch: a true apex, volume = base + h*A/3 exactly; TaperAngle
can't reach a point); I97, G01, G06, G07 (violet for a cut), G10.

Today: after H373 the op `loft` lofts between drawings (worker/loft.py) and Push/Pull has variants Join, Separate
piece, Connect and Sweep along a path. Move's pointer (`move_tool.gd` `_move_move`) snaps to points and locks axes with the arrows.

Reading path: the probe; worker/loft.py; push_tool.gd's Connect variant; move_tool.gd `_move_move` (snaps, arrow locks, free move).

Touches: viewport/tools/push_tool.gd, viewport/icons/ (to_point.svg, to_point_dark.svg), viewport/icons/build_icons.py,
worker/loft.py (new, from H373), worker/protocol_spec.py, docs/protocol.md, worker/serve.py and viewport/main.gd (PROTOCOL_VERSION),
tests/op_creations.json, worker/test_op_contracts.py, worker/test_link_composite.py, worker/scenario/99_loft.py (new, from H373), viewport/tests/quick/connect.gd (new, from H373),
viewport/tests/quick/variants.gd.

Request: `loft` takes `apex: Vec3` in place of a second section, and `cut?: boolean` (a SubtractiveLoft into the board
the drawing is on: a pyramid dimple, drawn violet). The variant "To a point": pick a drawing, then move the apex. Locked
on: it snaps to vertices, edge points and the profile's centre, and to the line through the centre along the drawing's
normal (typing a number sets the height on that line, G06). Free: anywhere else in space, with the arrows locking an
axis as Move does. The amber (or violet) draft shows at once (G01). Pushing into the board cuts; pulling out adds.
Refusals (an apex on the drawing's plane, a cut that goes through the board) say why and leave nothing (G10).
Checks: scenario (pyramid on a rect, cone on a circle, a dimple cut, a free apex off-centre, moving the apex by editing,
undo, reopen; volumes exact to the probe's formula); quick steps for locked, typed and free apexes; screenshots.

What can fail:
- The point sketch not placed from geometry (A03): reopen and check the apex lands where it was.
- An apex exactly on the profile's plane: refused, not a null shape.

Result line: the op's fields and screenshots.

Kind: feature
Brief effort: files_read=3 questions=0 revisions=0 full=false
