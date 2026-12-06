### H303 — Research: how FreeCAD could hold Napkin's guide lines

Author: Claude (integrator) | Date: 2026-12-05 | Status: answered | For: medium

Completes: T243

References: T243 and I90 (William, 2026-12-05: guides are Napkin's own for now; research how they could live in
FreeCAD as a few sketches, maybe one per plane guides are drawn on, about six, each with dozens of construction
lines, so they work like external geometry for FreeCAD's own sketches); H302 (the `guide` op: a point and an
optional direction); A21 (the .FCStd file is the model); Q18 (booleans and recompute cost).

Today: guides will exist only as Napkin ops in the journal (H302); FreeCAD sees nothing. Boards are PartDesign
Bodies built from sketches (worker/push.py, worker/line.py, worker/arc.py for how Napkin makes sketches today).

Reading path: worker/line.py and worker/arc.py (how a sketch is placed and constrained); worker/session.py `_apply`
(one transaction per op); worker/drawing.py (what drawings show, to keep guides off them); FreeCAD 1.1.4's Sketcher:
construction geometry, external geometry links (`addExternal`), and Draft's construction mode.

Touches: docs/proposals/T243-guides-in-freecad.md (new), probes/<this job>-guides-in-freecad/ (new).

Request:
1. Try, in freecadcmd 1.1.4, holding guides as sketches: one sketch per distinct guide plane, every guide a
   construction line (an infinite guide as a long segment), in a `Guides` group, hidden. Measure what it costs:
   time to add a guide to a sketch with 0, 12 and 48 guides already; recompute time of a 40-board model with and
   without 6 guide sketches of 24 lines; file size.
2. Check whether a board's sketch can use a guide as external geometry (`addExternal` to the guide sketch's edge),
   and what happens to it when the guide is deleted or undone (does the board's sketch break, and how).
3. Check undo: one guide per transaction added to an existing sketch, then `doc.undo()`: the sketch is as before.
4. Check drawings (worker/drawing.py) and export leave hidden guide sketches out, or what it takes.
5. Write docs/proposals/T243-guides-in-freecad.md: what works, the numbers, the risks (external geometry going stale
   when a guide moves or goes), and a recommendation for William (one sketch per plane, or another shape, or keep
   guides Napkin-only). Commit the probe scripts under probes/ (probes/README.md says how).

Checks: the probe reruns from its README; the proposal answers 1–4 with numbers.

Result line: the recommendation in one sentence and the cost per guide.

Brief effort: files_read=4 questions=1 revisions=0 full=false
Kind: research

Response — Codex, 2026-12-06 (`codex/h303-guides-in-freecad`, `8045564a`)

The [proposal](../proposals/T243-guides-in-freecad.md) and [probe](../../probes/H303-guides-in-freecad/README.md)
cover timing, undo, reopen, drawing/export, and native references. FreeCAD 1.1.4 retained all 144 construction
lines across reopen and restored the existing sketch in 93 add/undo cycles. The six sketches added 5,287 bytes
to the 40-board fixture. The last two full-recompute comparisons were 16.48 → 17.20 ms and 16.33 → 16.00 ms.
The TechDraw views, cut list, board list and GLB matched, with only revision labels differing in the shop SVG.

From FreeCAD: a construction segment supplies no shape edge for projection. A defining edge moved both a Part
Extrusion and a PartDesign Pad from Y = 20 to 35 mm. The Pad used a SubShapeBinder. When the edge was deleted,
both boards remained valid at their old position with empty live reference lists, even after reopening.
Undoing the deletion restored both links, including after a fresh save and reopen.

Changed from the brief: the 40-board benchmark uses the App::Part / Part::Extrusion features that Napkin
actually writes. A separate PartDesign Body and Pad check covers the native sketch workflow in the brief.

Result: 8045564a; FreeCAD 1.1.4 probe rerun and clean job quick test (331 checks); keep guides Napkin-only because grouped
construction lines expose no referenceable edges, and adding a native fixed guide to a sketch with 0, 12, or
48 lines took median 1.26, 1.44, or 1.74 ms in probes/H303-guides-in-freecad.
