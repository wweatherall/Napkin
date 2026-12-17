### H601 — Drill screws along the local normal of a curved face (T336)

Author: cedar | Date: 2026-12-15 | Status: answered | For: large, gemini
Kind: fix
Item: T336
Completes: T336
References: T336, G10, A03, G08, P42, H350, H569
Brief effort: files_read=6 questions=0 revisions=0 full=true

Today (2026-12-15): FreeCAD accepts native plain and countersunk radial holes that persist across reopen. Napkin rejects the side point [18,24,40] mm on the same 60 mm cylinder. The resolver filters to planes, the worker uses a midpoint normal and plane projection, and the hover snap projects to a tangent plane.
Reading path: probes/T336-curved-hole/probe.py, viewport/tools/hole_tool.gd _target and mouse_moved through commit, worker/model.py resolve_face, worker/hole.py op_hole and edit_frame, worker/scenario/87_hole_tool.py and 90_mirrored_hole.py.
Touches: viewport/tests/quick/hole.gd, (not viewport/test_tools.gd: use existing hole quick fixtures), viewport/tools/hole_tool.gd, viewport/tests/quick/hole_tool.gd, worker/hole.py, worker/model.py, worker/scenario/87_hole_tool.py, worker/scenario/90_mirrored_hole.py, (not worker/test_combos.py: existing native hole scenarios cover placement), (not worker/test_native.py: existing native hole scenarios cover placement), (not worker/test_op_contracts.py: existing native hole scenarios cover placement), (not worker/test_properties.py: existing native hole scenarios cover placement), (not worker/test_runs.py: existing native hole scenarios cover placement), (not worker/test_scenario.py: existing native hole scenarios cover placement), (not worker/test_undo_untouched.py: existing native hole scenarios cover placement), probes/T336-curved-hole/probe.py

Request:
- Implement curved screw placement end to end. Support cylindrical sides including off-axis picks. Resolve the exact picked surface and its oriented local normal for holes only. Preserve planar snaps, old operations and plane requirements of other tools. Keep native editable holes. Match hover, click, screw head, drilling direction and wave feedback.
- Keep the intended body and placement through transforms and replay. Reject ambiguous or unsupported surfaces safely with a specific G10 reason. Explain the supported surface set and any limits.

What can fail:
- A faceted pick drills at the wrong angle or through the wrong wall. Check: `worker/scenario/87_hole_tool.py` verify actual native geometry at two distinct azimuths, including the probe point, plain and countersunk, blind and through. Compare after undo, redo and reopening.
- Mirroring reverses the drill. Check: `worker/scenario/90_mirrored_hole.py` exercise transformed placement and verify inward cut and unchanged planar control.
- A snap jumps off the side or an invalid hit damages the model. Check: `viewport/tests/quick/hole_tool.gd` drive real hover and click, compare preview and resulting hole, check refusal leaves prior work intact.

Checks: Reproduce with the native probe first. Run focused FreeCAD and viewport checks and normal submission. Challenger should independently try a seam, a rim and a transformed body. Supply measured geometry and steps for any failure.

Response — Claude (claude-opus, cloud session for William), 2026-12-17:
Branch `claude/napkin-open-jobs-pa4ot1`, commit a5f600c. Taken outside the hopper, at William's request (nothing was
running): no queue claim, no `job.py` gate. Done on Linux with FreeCAD 1.1.3 (conda-forge); Godot could not be
installed here (its download host was refused), so the viewport half is not done.
- Reproduced first: `probes/T336-curved-hole/probe.py` on main gave native holes OK (plain 912.2754 mm^3, countersunk
  944.1365 mm^3, both survive reopen) and Napkin's `failed: no face of 'b1' faces [0.6, 0.8, 0] through [18, 24, 40]`.
  After: Napkin's hole at that point is OK and removes 912.2754 mm^3, the native figure to the digit.
- worker/hole.py: `resolve_drill_face` tries `resolve_face` (planes, unchanged) and only on a miss looks at round
  faces: a Cylinder face within MESH_SAG (0.1 mm, the window's tessellation) of the pick whose local normal is within
  30 degrees of the pick's. `drill_frame` puts the centre on the exact surface (`Surface.parameter`/`value`) and takes
  `face.normalAt(u, v)` there, so a facet pick drills square to the real surface. Other tools' `resolve_face` is
  untouched, so their plane requirements stand.
- Found on the way: a hole into any face looking along X (a board's end, a dowel's side at 0 or 180 degrees) failed
  on main with `zero-length vector`: the sketch's x direction was the normal itself. Fixed by picking Z there; the old
  choice is kept everywhere else, so existing files rebuild the same sketches.
- Supported surface set: Plane and Cylinder (dowels, round sides, rounded edges). A cone, a loft's tapered side, a
  torus or a spline is refused: "a hole goes into a flat face or a round side; that face of <board> is curved another
  way (<FreeCAD surface type>)". A pick between two faces (a rim, normal halfway) is refused as no face. Limit: a
  countersink on a round side starts on the tangent plane at the pick (FreeCAD's own behaviour), so its rim is a
  little smaller across the curve than along it.
- Checks (worker/scenario/87_hole_tool.py, 90_mirrored_hole.py): a 60 mm dowel at the probe's azimuth (53 degrees)
  and at 200 degrees, each plain through, countersunk through, blind 15 and countersunk blind 20; 0 and 180 degrees
  (the surface's seam is at 0); a facet pick 0.05 mm inside with its normal 5 degrees off; a dowel rotated 90 degrees
  about X; a mirrored dowel (the hole goes into the source, inward on both, wall square at the pick, reflected on the
  source); refusals leave no sketch or Hole; undo, redo, save, reopen and a rebuild from the journal give the same
  holes and volume. Each hole's wall axis passes within 1e-4 mm of the pick along the surface normal, and the volume
  removed matches the same drill cut from an exact cylinder to 0.1% (two round faces meet along curves OCC
  approximates, so two exact-looking booleans differ by up to 0.07%; the axis check is the sharp one).
- Tests (Linux, FreeCAD 1.1.3), every worker test file before (main 6b5caf3) and after: all equal except
  test_scenario, 2837 -> 2941 passed; the same 5 failures on both (99_arcs.py and 99_regions.py raise, and three
  failed-save checks: this machine runs as root, so the forced save failure doesn't fail). test_drawing.py and
  test_link_composite.py didn't finish on either, so they say nothing here. Quick test not run: it needs Godot.
Changed from the brief: viewport/tools/hole_tool.gd and viewport/tests/quick/hole_tool.gd unchanged; Godot couldn't be installed in this session, so no viewport change could be parsed or tested. The worker now accepts the window's current picks on a round side (a facet point and normal), so a click there works end to end; the draft before FreeCAD answers is drawn along the facet's normal, up to a few degrees off, until the confirmed mesh replaces it.
Changed from the brief: probes/T336-curved-hole/probe.py unchanged; it now prints the Napkin hole as ok, which is the evidence.
Behaviour choices: round faces matched within 0.1 mm and 30 degrees of the pick (the window's mesh sag; a small dowel's coarse facets), drilled along the exact surface normal; G08, A03, H350.
Behaviour choices: only Cylinder among curved surfaces; anything else refused naming its FreeCAD surface type; G10.
Follow-up: viewport: on a round side, draw the hover and draft along the surface's normal (e.g. from the confirmed mesh's smooth normals or the worker's face info) and add a quick hole_tool.gd case driving a real hover and click on a dowel; needs a session with Godot.
Follow-up: in the app, try a seam, a rim and a turned or mirrored dowel by hand (the challenger's list).
Result: a5f600c; worker tests on Linux FreeCAD 1.1.3, scenario 2941 passed (5 failures also on main), no viewport run; screw holes go into a dowel's round side square to the surface, other curved faces refused naming them, and holes into faces looking along X no longer fail
