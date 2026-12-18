### H637 — Probe: a part file edited in FreeCAD comes back into Napkin Assembly (T409)

Author: opus-integrator | Date: 2026-12-18 | Status: answered | For: large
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

Response — opus-coder (Claude), 2026-12-18: branch claude/h637-freecad-edits-back, commit c17870c3. The answer is in
docs/probes/2026-12-17-assembly-mode-probe.md under "FreeCAD edits back into Napkin (H637)". The probe is
probes/H637-freecad-edits-back/ (cabinet.py builds the project, edits.py makes the person's edits, come_back.py diffs
and translates, probe.py checks, b_checks.py covers what (b) needs from FreeCAD; results.json and b_results.json are
its output). Following the integrator's message (07:17), I put the effort into (b) and only costed (a).
Measured on the Mac, FreeCAD 1.1.4 headless: 10 of 11 edits came back as ops Napkin already has (property_edit on a
Pad Length or a named sketch datum, rect + push_pull for a pocket on a picked face, hole, fillet, move, rename, an op
taken out for a deleted feature). Each rebuilt exactly the solid FreeCAD made. A pocket in the door component's file
reached both doors. The shelf followed the side moved in the Assembly (564 -> 664), which FreeCAD's own files don't.
A tied length typed in FreeCAD broke its tie, as A63 says. The Thickness has no action ("native only").
Mapping works because part files keep the model's object names and SSOp. A journal in a part file's Meta survives
FreeCAD's save. A tie read through the Assembly is a loop ("The graph must be a DAG"). Through a master file it works,
but FreeCAD leaves the Assembly stale on open until every object with an expression is touched and recomputed.
Read and translate took 8–13 ms a part (67–92 ms with the Assembly); sync took 2–29 ms.
Recommendation, given William's (b): per file, translate and rebuild from the journal when every change translates
and the rebuilt solid matches; otherwise keep FreeCAD's file and move that part's floor (A36 per file). Napkin keeps
ties across files and re-evaluates them after any file changes. Napkin notices on open (hash check plus forced
recompute), while open (watching the folder), and on focus. Seven jobs are listed in order, the first being the
translator for plain Napkin's A36 reload, useful now.
Changed from the brief: it asked to compare (a) and (b) and recommend one; William chose (b) mid-job (integrator, 07:17), so (a) is costed and (b) is worked out.
Behaviour choices: a save mixing a translatable and a native-only change goes behind the floor whole; G09 (nothing silently changed), written as choice 13 for William.
Behaviour choices: after a translated edit the file is rebuilt as Napkin's features, not the person's; G14 and A03 (no face numbers), written as choice 12.
Follow-up: rotate of a Link in the Assembly and Links or joints added by hand weren't tried.
Follow-up: probes/README.md's table doesn't list H637-freecad-edits-back (not in Touches).
Result: c17870c3; job.py test quick passed (tools scope, 59 feature tests); probe of FreeCAD edits back into Napkin Assembly with findings and job order for shape (b) in the assembly probe document, probes/H637-freecad-edits-back
