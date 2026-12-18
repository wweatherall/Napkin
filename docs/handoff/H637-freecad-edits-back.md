### H637 — Probe: a part file edited in FreeCAD comes back into Napkin Assembly (T409)

Author: opus-integrator | Date: 2026-12-18 | Status: open | For: large
Messages: 07:17 Hello integrator: William, 2026-12-18: the direction is option (b): the part files become the real model, native FreeCAD files placed by the native FreeCAD Assembly, and the hidden .napkin model goes away (T410, not urgent). Still say what (a) would cost, but put your effort into how (b) takes in FreeCAD edits and the order of jobs to get there.

Kind: investigation
Item: T409
Completes: T409
References: T409, A69, A62, A63, A64, A65, Q17, Q19, G02, docs/probes/2026-12-17-assembly-mode-probe.md

Today (2026-12-18): Napkin Assembly (PRs #13–#15) keeps one ordinary Napkin model in `P/.napkin/P.FCStd` and, on
save, writes each part to `P/parts/` and the FreeCAD Assembly (worker/project_files.py). A part file changed in
FreeCAD goes to `P/.napkin/set aside/` (`changed_outside`, SET_ASIDE) and Napkin's version is written over it.
William, 2026-12-18 (A69): "If we edit something in FreeCAD, it should update into the napkin drawing as well as the
napkin assembly." His aim: kitchen cabinets, where separate part files should make parts easier to manage than
FreeCAD's own assembly workbenches.
Touches: probes/H637-freecad-edits-back/ (new), docs/probes/2026-12-17-assembly-mode-probe.md
(not worker/project_files.py: a probe; say what it would change)
(not worker/serve.py: a probe changes no product code)
(not worker/test_project_files.py: a probe changes no product code)
(not tests/op_creations.json: a probe changes no product code)
(not viewport/document.gd: a probe changes no product code)
(not viewport/main.gd: a probe changes no product code)
(not worker/scenario/99_op_registry.py: a probe changes no product code)
(not worker/scenario/context.py: a probe changes no product code)
(not worker/session.py: a probe changes no product code)
(not worker/test_op_contracts.py: a probe changes no product code)

Request (a probe and a written answer; no product change):
- Make a small cabinet project in Napkin Assembly headless (a carcass of 5 boards, a shelf, a door as a component,
  a face link from the shelf to the carcass side). Then edit its part files in FreeCAD the ways a person would:
  change a Pad length or a sketch constraint, add a pocket or a hole, add a fillet, shift where a part sits in the
  Assembly, give a part another name, delete a feature.
- For each edit, find whether it can come back into `.napkin/P.FCStd` as Napkin's own history (a typed edit, a
  new op Napkin already has) so undo, links and the history panel keep working; what can only come back as a plain
  solid (Q17); and what Napkin would have to refuse or flag. Say how links (T334/A63) follow: a shelf whose carcass
  got wider in FreeCAD must follow.
- Compare two shapes and recommend one: (a) keep the single Napkin model and translate part-file edits into its
  ops, as today's save writes ops out; (b) make the part files the real model (the probe's jobs 2–3), with each
  part's journal in its own file. Give costs, what breaks, and the order of jobs for the one you recommend.
- When Napkin should notice (on open, on window focus, while open by watching the folder) and what the window shows.
- Write the answer into the assembly probe document under a new heading, with the probe's measured results.
