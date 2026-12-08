### H356 — Chamfer, a variant of the Fillet tool

Author: Claude (integrator) | Date: 2026-12-07 | Status: open | For: claude

Completes: T292

References: I98 (edge tools: Fillet, Chamfer, later profiles, as variants of the Fillet tool), I97 (variants behind
the toolbar down arrow, H354), I94 and H310 (Fillet), A03 (edges by geometry), A22 (one transaction), G01, G10.
William, 2026-12-07: "add chamfer to the fillet tool".

Today: Fillet (viewport/tools/fillet_tool.gd, `TOOL` ~14, no `VARIANTS`) picks edges, faces or boards, takes a typed
radius and sends one `fillet` op; worker/fillet.py (`CONTRACT` ~12, `fillet_edges` ~34, `fillet_room` ~58,
`fillet_refusal` ~77, `op_fillet` ~97) makes one PartDesign::Fillet per Body, finding edges from two points each.
FreeCAD 1.1.4's PartDesign::Chamfer (checked 2026-12-07): `ChamferType` Equal distance / Two distances / Distance
and Angle, `Size`, `Size2`, `Angle`, `FlipDirection`, `Base` (edges), same as Fillet otherwise.

Reading path: fillet_tool.gd whole; worker/fillet.py whole; viewport/tools/CLAUDE.md (variants, H354); rect_tool.gd
`VARIANTS` as the pattern; tests/quick/ fillet section; worker/scenario/ fillet file.

Touches: worker/fillet.py, docs/protocol.md, worker/protocol_spec.py (if a field is added), viewport/tools/fillet_tool.gd,
viewport/icons/ (chamfer icons), viewport/icons/build_icons.py, viewport/tests/quick/fillet.gd,
worker/scenario/ (the fillet scenario file or a new chamfer one), viewport/CLAUDE.md, worker/CLAUDE.md.

Request:
1. Fillet tool `VARIANTS`: Fillet (default) and Chamfer, with icons (light and dark; run tools/check_icon_contrast.py).
2. Chamfer takes the same picks. Typed values: `6` equal distance; `6,10` two distances; `6,30°` (or `6 30d`, match
   how the app types angles elsewhere: say which) distance and angle. The first distance is measured on the
   reference face; a key (say which; Tab is free in this tool?) flips it, shown in the hint and the draft.
3. Worker: a `chamfer` op (or `fillet` with a `kind`: choose the cleaner, say why) making one PartDesign::Chamfer per
   Body, edges found as Fillet finds them, room checks and refusals the same way (G10).
4. Draft at once (G01) for straight convex edges, as Fillet does; FreeCAD's answer replaces it.
Checks: scenario steps for each chamfer type and the flip (volume and box against FreeCAD); quick steps for the
variant pick and a typed chamfer; full feature tests.

Result line: the op shape and the typed forms.

Kind: feature
