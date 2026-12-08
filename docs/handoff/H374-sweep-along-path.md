### H374 — Sweep along a path: a Push/Pull variant for bent parts

Author: Claude (integrator) | Date: 2026-12-08 | Status: queued (after H373) | For: medium

Item: T295
Completes: T295

References: docs/proposals/T294-T297-four-features.md ("T295 Connect": the sweep, a bent lamination); probes/H358-four-features/t295_connect.py
(AdditivePipe of a rect along a line+arc spine is valid; Sections shrink the profile along it); worker/profiles.py
(H360: SubtractivePipe/AdditivePipe placed sketches, Mode, Transition, validity checks: the pattern to follow); I97, G01, G10.

Today: after H373 Push/Pull has variants Join, Separate piece and Connect (op `loft`, worker/loft.py). Lines, arcs
and curves are drawings (`line`, `arc`, `curve` ops).

Reading path: H373's variant and op; worker/profiles.py (the pipe and its checks); the line, arc and curve ops in
docs/protocol.md.

Touches: viewport/tools/push_tool.gd, viewport/icons/ (sweep.svg, sweep_dark.svg), viewport/icons/build_icons.py,
worker/loft.py (new, from H373), worker/protocol_spec.py, docs/protocol.md, worker/serve.py and viewport/main.gd (PROTOCOL_VERSION,
`redo`), viewport/document.gd, tests/op_creations.json, worker/test_op_contracts.py, worker/test_link_composite.py, worker/scenario/99_op_registry.py,
worker/scenario/99_loft.py (new, from H373), viewport/tests/quick/connect.gd (new, from H373), viewport/tests/quick/variants.gd.

Request: op `sweep`: `profile: {rect: id}`, `path: string[]` (line, arc and curve ids that join end to end), `body`.
FreeCAD: `PartDesign::AdditivePipe` with the path's own edges as the spine (live), in a new Body, or in the profile's
board when the profile is on its face. The variant "Sweep along a path": click the profile, then the path; the amber
draft sweeps at once; refusals (a path that doesn't start on the profile's plane, a bend tighter than the profile, a
result that isn't one valid solid) say why and leave nothing (G10).
Checks: scenario (rect along line+arc, along a curve, editing the path, undo, reopen); quick steps; screenshots.

What can fail:
- A path whose pieces don't join (0.001 mm gaps from snapping): join within the tolerance or refuse, naming the gap.
- Reopen: the sweep still follows the path's drawings.

Result line: the op's fields and screenshots.

Kind: feature
Brief effort: files_read=3 questions=0 revisions=0 full=false
