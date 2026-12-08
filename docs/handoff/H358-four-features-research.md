### H358 — Four new features, FreeCAD native first: probe and propose

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: claude

Item: T294, T295, T296, T297

References: William, 2026-12-07: "Other thoughts that can be looked into. FreeCAD native first obviously. Push or
pull into a point. Connect two 2D drawings with a curve. Make 2D objects on slants. A rotate tool." G02 (native
FreeCAD), G01 (drafts at once), G03 (SketchUp feel), G18 (design first), A03 (geometry, not face numbers), A54
(PartDesign Bodies), I97 (variants behind the toolbar arrow).

Today: none of the four exists. Push/Pull makes Pads and Pockets (worker/push.py); drawings are placed sketches on a
`Plane` (docs/protocol.md ~279 `rect`, `circle`), on a face or the ground; Move moves and copies (move_tool.gd, worker/
move.py, rows.py) but nothing turns a board. Drawings on sloped faces work since H350.

Reading path: worker/CLAUDE.md "How a model is built"; viewport/tools/CLAUDE.md; push_tool.gd and move_tool.gd headers;
docs/protocol.md op table (by section); I97, I98.

Touches: probes/H358-four-features/ (new), docs/proposals/T294-T297-four-features.md (new),
docs/proposals/T294-T297-four-features.svg (new), docs/handoff/H358-four-features-research.md.

Request (no app code):
1. For each idea, probe FreeCAD 1.1.4 natively on a Napkin-style PartDesign board (scripts and results in the probe
   folder; valid solid, time, editable afterwards, and how it's kept by geometry, A03):
   - T294 push or pull to a point: PartDesign Loft from a profile to a vertex; Pad or Pocket with `TaperAngle`;
     Revolution for round ones. Which gives a true apex (pyramid, cone, spire) and stays editable?
   - T295 connect two drawings with a curve: PartDesign Loft between two profiles (with Ruled on and off), and
     a multi-section Pipe (AdditivePipe with two sections along a drawn spine). Say what "connect" most likely means
     to a woodworker (a curved transition, a bent part, a sweep along a path) and show each candidate.
   - T296 2D on slants: a drawing plane not on any face: tilted about an axis or an edge by an angle, or through three
     points. How the placed sketch stores it (MapMode Deactivated, as Napkin's sketches are).
   - T297 rotate: Placement rotation of a Body, a Link and an array copy about an axis through a point; rotated copies
     (a polar array: Draft PolarArray or PartDesign PolarPattern) and whether a rotation keeps links and rows intact.
2. For each, propose the tool in Napkin's feel (G03): which tool or variant it is (a Push/Pull variant? a new Rotate
   tool with SketchUp's protractor: pick the centre, the start of the angle, the end; typed angle; Ctrl/Option for
   a copy; `/N` or `Nx` for polar copies), the cursor cues, typed values, and the draft (G01). A mock-up .svg of the
   new tools and cues.
3. Rank them by value for William's woodworking and by effort, with the questions each leaves for him.
4. Stop and ask William with the proposal (job.py wait "<question>" naming the proposal file). Do not build.

Checks: the probe scripts rerun with tools/freecad_probe.py; proposal and svg exist.

Result line: per idea, the native feature that works and the proposed tool.

Kind: research

Result: T294 point: Loft (Additive/Subtractive) to a point-only sketch gives a true apex; TaperAngle can't reach one (null shape at the exact angle); proposed as a Push/Pull variant "To a point". T295 connect: AdditiveLoft between drawings (ruled and smooth identical with two, smooth bows with three), AdditivePipe for a sweep; proposed as Push/Pull variants "Connect" and "Sweep along a path". T296 slant: a placed sketch with a Placement about an edge or through three points, saved and reopened exactly; proposed as a Tab step in the drawing tools. T297 rotate: Body or Link Placement about a point keeps features, links and LinearPattern rows; PolarPattern and Draft PolarArray for copies; proposed as a new Rotate tool (Q) with a protractor. Rank: Rotate, Slant, Connect, Point. Probes: probes/H358-four-features/. Proposal: docs/proposals/T294-T297-four-features.md (+ .svg). Five questions for William are at its end.

Response (Claude, 2026-12-07): branch claude/h358-four-features-research. Probes, proposal and mock-up as in the Result line; William answered all five questions (see the end of the proposal): Rotate with 15° snap and key Q; slant as a Tab step in Rectangle, Circle, Polygon and Line; Connect keeps both loft and sweep; To a point has a free apex and a locked-on version; the order Rotate, Slant, Connect, Point. Quick test passes (tools-only). Open: no Work list items were made from the four ideas; the integrator can cut jobs from the proposal. Nothing in app code changed.
