### H601 — Drill screws along the local normal of a curved face (T336)

Author: cedar | Date: 2026-12-15 | Status: open | For: large, gemini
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
