### H356 — Chamfer, a variant of the Fillet tool

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: claude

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

Response (Claude worker): done as briefed. Fillet's `VARIANTS` are Fillet and Chamfer (arrow, Tools submenu, or F again; `chamfer` icons light and dark, contrast passes). Op: a separate `chamfer` op, not a `kind` on `fillet`, because its fields differ (a radius against a distance, a second number and a flip); `op_chamfer` sits in `FilletActions` (fillet.py, now `CONTRACTS`), one PartDesign::Chamfer per Body, edges found as Fillet finds them, refusals in words (`can't chamfer 4 edges of Board 1 at 30 mm: the face beside them is only 18 mm across`). Protocol 45 -> 46. FreeCAD measures `Size` from whichever face its own order puts first, and that differs from edge to edge (probes/H356-chamfer), so the rule is geometric and shared: the reference face is the one whose outward normal has the larger (z, y, x) (top face of a top edge); the worker probes each edge with a tiny Part chamfer and sets FlipDirection per edge, making a second PartDesign::Chamfer only when edges need opposite flips (the second group's edges are found again by their middles). Tab flips (Push/Pull's Tab path in keys.gd `before_gui`, free in this tool), said in the hint ("First distance on the upper face; Tab for the lower") and sent as `flip`. Angles: the app typed none before (Arc's sweep is bare degrees); the box takes `°`, `deg` or `d` after the number in the second slot (`6,30°`), sent to the tool as `,30d`. Draft: square convex edges get a flat bevel (cut strips as Fillet's, mitred where two bevels meet, a small closing triangle at a lone end); other edges wait for FreeCAD. Checks: scenario 87_chamfer.py (equal, two distances, flip, angle, vertical edges left and right, four top edges, refusals; volumes and vertices against FreeCAD), quick steps in tests/quick/fillet.gd and variants.gd (747 passed), op-contract and registry tests.
Changed from the brief: new op also needed the sample in test_op_contracts.py, `chamfer` in 99_op_registry.py, `"chamfer": "ch"` in document.gd, `fillet` takes `accepts_pair` in measure_box.gd, keys.gd for Tab; `_too_big` now takes the typed spec. The new quick lines use `m.doc` and `m.rejections` instead of reaching through `m`.
Not done: the draft shows only square convex edges (a slanted edge's bevel arrives with FreeCAD's answer); no preview before typing (G13) of which face the first distance lands on, only the hint; a mixed-flip group (two Chamfer objects) has no GUI shot.

Result: op `{"type": "chamfer", "targets": [{body, a, b}], "size": mm, "kind"?: "equal"|"distances"|"angle", "size2"?: mm (distances) or degrees (angle), "flip"?: bool}`; typed `6` equal, `6,10` two distances, `6,30°` (or `30d`, `30deg`) distance and angle; Tab flips the first distance's face. Probes: probes/H356-chamfer.
