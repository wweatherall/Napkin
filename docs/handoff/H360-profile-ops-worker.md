### H360 — Edge profiles, worker side: profile_cut and profile_add ops with presets

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: claude

Item: T298

References: I98 (William's ruling and its H357 decisions), docs/proposals/T293-edge-profiles.md and .svg (the design William approved 2026-12-07: one number scales uniformly, W,D stretches; user library plus a copy embedded in each model; docked graph-paper editor drawing only the open curve with a 45 degree mirror; pick then type, drag later), probes/H357-profiles/ (README.md, results.md, probe.py, probe_limits.py: what FreeCAD 1.1.4 does), I97, H356 (Chamfer: the pattern to follow), G01, G02, G10, A03.
William, 2026-12-07, added after the proposal: "the inside corner should behave like a router with a bearing on the
bottom of the bit."

Today: no profile ops. worker/fillet.py finds edges by two points (`fillet_edges`) and makes PartDesign::Fillet and
(H356) PartDesign::Chamfer per Body. H357's probe built SubtractivePipe / AdditivePipe with placed sketches
(MapMode Deactivated), Mode Binormal with the reference face's normal, Transition Right corner.

Reading path: the proposal sections 1, 4, 5; probes/H357-profiles/README.md and probe.py; worker/fillet.py; worker/CLAUDE.md.

Touches: worker/profiles.py (new), worker/fillet.py, worker/protocol_spec.py, docs/protocol.md, viewport/main.gd and
worker/serve.py (PROTOCOL_VERSION), worker/test_op_contracts.py, worker/scenario/99_op_registry.py,
worker/scenario/99_profiles.py (new), viewport/document.gd (op id prefix), worker/CLAUDE.md.

Request:
1. Ops `profile_cut` and `profile_add` (fields per the proposal: targets as EdgeRefs or a face for its whole outline,
   the reference face, the profile as normalized segments embedded in the op, size or width,depth, flip). Five presets
   (cove, ogee, Roman ogee, bead, roundover) as segment data in worker/profiles.py. One PartDesign pipe per Body per op,
   in one transaction (A22); sketch placed from geometry, never face numbers (A03).
2. The probe's two rules: extend the cutter past the side face on obtuse sides (the air box); check
   `pipe.Shape.isValid()` and one solid, refusing with a clear message naming the edge (G10).
3. William's addition, probe first: an inside (concave) edge also takes a **profile cut** like a router bit with a
   bearing on its bottom, the bearing riding one face (the wall) while the profile cuts into the other at the corner.
   Probe it with SubtractivePipe in probes/H360-bottom-bearing/ (which face the bearing rides, how deep it cuts,
   whether the result is what a router would leave). If it's sound, support it in `profile_cut` on concave edges;
   if the geometry is unclear, describe what you'd build and ask William (job.py wait) before building it.
4. Scenario: cases (a)-(e) of H357, the bottom-bearing inside cut, editability (a changed size), undo and reopen.
Checks: full feature tests; scenario passes.

Result line: the op fields, and what the bottom-bearing probe showed.

Messages: 21:16 opus-integrator: Integrator (William, 2026-12-07): profiles will also hold curves. Besides lines and arcs, the profile segment schema takes a cubic B-spline by control points, FreeCAD Sketcher's own (Part.BSplineCurve, degree 3; a sketch takes it, not Part.BezierCurve), stored as its normalized poles. Probe a SubtractivePipe whose profile has one such curve, closed with lines, along a straight edge and around a rectangle; build the sketch with it in profiles.py. Nothing else changes.

Response (Claude worker): done as briefed, branch claude/h360-profile-ops-worker. Worker ops `profile_cut` and `profile_add` in new worker/profiles.py (`ProfileActions`), protocol 47, B-spline segments added at the integrator's message; scenario 99_profiles (deep too), op contracts and quick tests pass.
Changed from the brief: the op also needed `FaceRef` and the profile samples in test_op_contracts.py, `profile_*` in 99_op_registry.py (and `ProfileActions` in MIXINS), `pc`/`pa` in document.gd, the docs/protocol.md hello example, and docs/dependency-map.md regenerated. Minimum size is 0.01 mm (0.001 made a cut too small to register). A cut deeper than the board is refused. `flip` needs the edges to meet one other flat face.
Not done: the window's tool, cues and profile editor; the presets live in `PRESETS` only and are not sent in hello yet; the mixed inside/outside edge set is refused rather than split.

Result: Ops `profile_cut` / `profile_add` (protocol 47, worker/profiles.py, `ProfileActions`): `face` (FaceRef, the reference face the router base rides), `targets?` (EdgeRefs of it; none = the face's whole outline), `profile {name, segments?}` (open curve in the unit square from (1,0) on the reference face to (0,1) on the side face: lines, arcs, and cubic B-splines by poles; no segments = the preset name: cove, ogee, roman ogee, bead, roundover), `size` (uniform, circles exact) or `width`+`depth` (stretch; arcs become ellipses), `flip` (ride the other face). One Subtractive/AdditivePipe per Body in one transaction; sketch placed from geometry; Binormal along the face normal, Right corner; cutter reaches past a leaning side face (no lip); the Shape is checked valid and one solid; refusals name the edge and leave nothing behind (edge off the face, mixed inside/outside, add on an outside edge, depth through the board, a curve tighter than the profile is wide). profile_add uses the preset's curve turned half way round so a cove stays a cove. Bottom-bearing probe (probes/H360-bottom-bearing): sound. On an inside edge profile_cut with the bearing riding the wall cuts the profile into the floor up to the wall: cove 8 on a 200 mm wall removes exactly pi r^2/4 x 200, the wall's face is untouched (13,600 mm^2 = wall plus the groove's side), valid single solid, L-shaped walls and 8 x 4 ellipses work too; supported in profile_cut on concave edges with no question to William. B-spline segment probed along an edge and around a rectangle: valid. Scenario 99_profiles (cases a-e, bottom-bearing, five presets, own segments, B-spline, changed size, refusals) passes, deep too; quick 747 pass. Not done: the window's tool and the profile editor (later jobs); presets are in worker/profiles.py `PRESETS` only, not yet sent in hello.

Kind: feature
