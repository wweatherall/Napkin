### H357 — Edge profiles, router style: probe and design first

Author: Claude (integrator) | Date: 2026-12-07 | Status: queued (after H356) | For: large

Completes: T293

References: I98 (William's ruling, read it whole), I97, I94/H310 (Fillet), G01, G02, G03, G18 (design first), A03.

Today: no profile feature. FreeCAD 1.1.4 has PartDesign::SubtractivePipe and AdditivePipe (checked 2026-12-07):
`Profile` (a sketch), `Spine` (edges), `Mode` Standard/Fixed/Frenet/Auxiliary/Binormal, `Transition` Transformed/
Right corner/Round corner, `Transformation` Constant/Multisection/Linear/S-shape/Interpolation. No profile library.
After H356 the Fillet tool has variants (Fillet, Chamfer).

Reading path: I98; worker/fillet.py (edge finding by geometry); fillet_tool.gd; FreeCAD's PartDesign pipe docs.

Touches: probes/H357-profiles/ (new), docs/proposals/T293-edge-profiles.md (new),
docs/proposals/T293-edge-profiles.svg (new), docs/handoff/H357-edge-profiles-design.md.

Request (no app code in this job):
1. Probe, FreeCAD only (scripts and results in probes/H357-profiles/): on a PartDesign board, a cove and an ogee
   profile swept with SubtractivePipe (a) along one straight edge, (b) around a rectangular top's whole outline
   (Right corner: mitred corners like a router), (c) around a top with a curved or angled side (faces meeting the
   reference face at 60 and 120 degrees), (d) an asymmetric profile flipped to the other reference face, and
   (e) AdditivePipe along an inside corner (a cove moulding). For each: valid solid, time, what failed and why;
   how the profile sketch is placed and kept square to the edge and the reference face (A03: from geometry, never
   face numbers); whether it stays editable (change the profile, the edge moves).
2. Design, written in docs/proposals/T293-edge-profiles.md with a mock-up .svg:
   - the Fillet tool's variants after this (Fillet, Chamfer, Profile cut, Profile add) and how a profile is picked
     (presets: cove, ogee, Roman ogee, bead, roundover; then custom);
   - the profile editor William described: a square of 2D graph paper beside the model, drawn with the line and arc
     tools' feel, snaps to the grid, the square's corner and edges, and the 45 degree symmetry line (draw one half,
     mirror it); it marks the reference face(s); where profiles are kept (in the model file, a user library, both);
   - which edges accept a profile (I98: any edge riding a flat reference face; whole outlines of a flat face) and how
     the cursor shows the reference face and direction;
   - what a drag or typed size does (scale the profile? its depth and width?).
3. Stop and ask William with the proposal (job.py wait "<question>" naming the proposal file), then write the
   follow-on build jobs' outline in the response. Do not build.

Checks: the probe scripts rerun with tools/freecad_probe.py; the proposal and svg exist.

Result line: what the probe found for (a)-(e), and the proposal's path.

Kind: research
