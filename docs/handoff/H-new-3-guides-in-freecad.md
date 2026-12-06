### H-new-3 — Research: how FreeCAD could hold Napkin's guide lines

Author: Claude (integrator) | Date: 2026-12-05 | Status: open | For: medium

Completes: T243

References: T243 and I90 (William, 2026-12-05: guides are Napkin's own for now; research how they could live in
FreeCAD as a few sketches, maybe one per plane guides are drawn on, about six, each with dozens of construction
lines, so they work like external geometry for FreeCAD's own sketches); H-new-2 (the `guide` op: a point and an
optional direction); A21 (the .FCStd file is the model); Q18 (booleans and recompute cost).

Today: guides will exist only as Napkin ops in the journal (H-new-2); FreeCAD sees nothing. Boards are PartDesign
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
