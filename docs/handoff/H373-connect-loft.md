### H373 — Connect: a Push/Pull variant that lofts between drawings

Author: Claude (integrator) | Date: 2026-12-08 | Status: queued (after H372) | For: large

Item: T295

References: docs/proposals/T294-T297-four-features.md ("T295 Connect"; William: keep both the loft and the sweep, as two
variants); probes/H358-four-features/t295_connect.py and .out.txt (AdditiveLoft between drawings on any planes; with two
sections ruled and smooth are identical; with three the smooth loft bows past the sections; a loft from a board's top
face makes one solid); I97 (variants), A03, G01, G02, G10.

Today: Push/Pull (`viewport/tools/push_tool.gd`) has variants Join and Separate piece (`VARIANTS`); op `new_board`
makes a board from a drawing (`worker/model.py` `op_new_board`, `worker/push.py`). Drawings are rectangles, circles,
polygons, line loops and (H363) curves, each a placed sketch with a profile id (`RectId`).

Reading path: the proposal's T295 section; probe t295_connect.py; push_tool.gd `VARIANTS`, `set_variant` and how a pick of a
drawing becomes `new_board`; worker/push.py `_new_board_op`; worker/model.py `op_new_board`.

Touches: viewport/tools/push_tool.gd, viewport/icons/ (connect.svg, connect_dark.svg), viewport/icons/build_icons.py,
worker/loft.py (new), worker/protocol_spec.py, docs/protocol.md, worker/serve.py and viewport/main.gd
(PROTOCOL_VERSION, `redo`), viewport/document.gd (op id prefix), tests/op_creations.json, worker/test_op_contracts.py,
worker/scenario/99_op_registry.py, worker/scenario/99_loft.py (new), worker/test_link_composite.py, viewport/tests/quick/connect.gd (new),
viewport/tests/quick_runner.gd, viewport/tests/quick/variants.gd, viewport/tools/CLAUDE.md, worker/CLAUDE.md.

Request:
1. Op `loft`: `sections: [{rect: id} | {face: FaceRef}]` (two or more, in order), `ruled?: boolean = false`, `body:
   string` (new BodyId when no section is a board's face). FreeCAD: a `PartDesign::AdditiveLoft` in the board's Body
   when the first section is a board's face; else a new Body holding it. Sections stay the drawings' own sketches (live:
   editing a drawing changes the loft, G04). One transaction (A22).
2. The variant "Connect" under Push/Pull's arrow: click a drawing or a face, then another; the amber loft draft shows
   at once (a straight ruled draft is enough for two sections; G01); a third click adds a section; Return or a double
   click finishes; Tab toggles Smooth / Ruled (said in the hint). Refusals (sections that cross, a section on the same
   plane as the last) say why and leave nothing (G10).
Checks: scenario 99_loft (rect to circle on parallel planes, tilted, three sections smooth and ruled, from a board's top
face as one solid, editing a section, undo, reopen); quick steps for two and three sections; screenshots light and dark.

What can fail:
- A loft whose sections twist (rect corners matched to the wrong corners): check the volume against the probe's.
- Reopen: the loft's sections come back linked to the drawings.
- A loft from a face of a row's host or a component: say what happens; refuse if it isn't a valid single solid.

Result line: the op's fields and screenshots.

Kind: feature
Brief effort: files_read=5 questions=0 revisions=0 full=false
