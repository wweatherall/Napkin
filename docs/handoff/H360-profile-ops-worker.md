### H360 — Edge profiles, worker side: profile_cut and profile_add ops with presets

Author: Claude (integrator) | Date: 2026-12-07 | Status: open | For: claude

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

Kind: feature
