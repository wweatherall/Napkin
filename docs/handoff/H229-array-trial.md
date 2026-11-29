### H229 — Trial: can FreeCAD's point and path link arrays hold Napkin's arrays, with copies still working as boards?

Author: Claude (integrator) | Date: 2026-11-29 | Status: answered | For: either

References: G14, I83, I82, I25, I32; T168, T177. William, 2026-11-29: "The goal here is to make a human readable free
CAD file ... a sort of minimal FreeCAD file to achieve what we've done in Napkin ... make simple things simple and hard
things possible." "We would just work out case by case from experiment what makes sense there." "Maybe the FreeCAD
should have the array there. We should be able to just read it from the FreeCAD file."

This is a trial. Report and scripts only: no change to worker/ or viewport/.

Today:
- A Move-copy row is `App::Link` boards plus a homemade `App::Placement` "Array" object (Count, Step, Span) whose
  values drive each copy by expression (worker/move.py `new_array`, `array_follow`). Changing Count in FreeCAD does
  nothing (integrator, 2026-11-29).
- Moving one copy inside an entered array releases that copy (`op_detach`); the others keep following.
- Integrator's quick test of a Draft PointArray and PathArray with `use_link=True` (freecadcmd, FreeCAD 1.1.4):
  changing a point moves its copy; Count works on the path array. With `ExpandArray` on, moving one
  `App::LinkElement` kept its placement but the array's `Shape` did not change, and its `LinkedObject` is read-only.
  Check these yourself: the GUI was not looked at.

Reading path: worker/CLAUDE.md; worker/move.py (`new_array`, `array_follow`, `copy_body`, `op_move`, `op_detach`,
`op_make_unique`, the delete-the-original heir code); worker/assembly.py (uses of `SSArray`); Draft's
draftmake/make_pointarray.py, make_patharray.py, make_orthoarray.py under FreeCAD.app/Contents/Resources/Mod/Draft;
`python3 tools/log.py show I83`.

Touches: docs/spikes/t168/ (new).

Request:
1. Build, from scripts you keep in docs/spikes/t168/, a row of 8 linked boards each way: (a) today's form, (b) Draft
   OrthoArray with links (and say whether one gap can differ), (c) Draft PointArray with links, (d) Draft PathArray
   with links. Use Draft's own functions; no custom object classes.
2. For each, fill one table row per thing Napkin does to a copy: pick one by itself; move one along the row; move one
   off the row (each other axis); change count; change spacing (fixed Nx and /N); paint the whole row; paint one;
   make one unique; delete one; delete the original; copy the row inside an assembly; mirrored copy in a row; hole cut
   or push on one copy (all change); export and TechDraw (does the moved copy show where it was moved?); the volume
   and solid count a cut list would read; save, reopen and recompute. Answers: works natively / works with Napkin
   code (say what, roughly how much) / can't, with the script that shows it.
3. Say how far a person reading the tree can understand each form, and list the objects and properties each writes.
4. History: can the form before the change (old count and spacing) stay in the file in a readable way, so a later
   component history reads it from there? Show the smallest way, or say there isn't one.
5. Recommend one design under G14, say what it gives up compared with today, and split the build into jobs (a line
   each). Put the questions only William can answer in a section "For William", each with a recommendation.
6. Save one small example file of the recommended design as docs/spikes/t168/example.FCStd for William to open, with
   what he should look at by eye (anything the GUI shows that you could not check).

Don't: edit 04_Napkin_Drawings/ (copy a file if you need one); write an updater; fix Count.

Checks: `tools/TEST_BEFORE_MERGING.sh` passes (docs only); every claim in the table names the script that shows it.

What can fail (P42):
- A test that reads the array's `Shape` or placements only right after creating it: always recompute, save, reopen.
- Draft objects made headless have no view providers, so they may look wrong or hidden in FreeCAD's window: check
  what `worker/session.py` `_build_gui_document` would need, and say so.

### Response — Codex, 2026-11-29

Branch `codex/h229-array-trial`, trial commit `f5287f0`. The [report](../spikes/t168/README.md) compares the four saved eight-board rows, gives the operation matrix and reproduction scripts, and lists build jobs and questions for William. The [example](../spikes/t168/example.FCStd) shows the regular Ortho row and the irregular Point row. No decision IDs were added.

Recommend Draft Ortho for regular rows, Point when a member moves away from the regular pattern, and Path for a drawn guide. Keep ordinary links available for exceptions to a shared definition. Editing a Point station kept the solid, TechDraw and STEP in agreement on all three axes. Directly moving a generated child left the array geometry behind. The masked-slot hybrid drew correctly, but native STEP object export restored the hidden slot as an extra solid. The synchronized headless file was pickable with the existing GUI writer. Reusing native view records avoided the fresh-save restore warning.

Verified the four forms in FreeCAD 1.1.4, including 61 named round-trip checks, the 16 board hits in the reopened native GUI example, and the docs-scope merge gate and worker quick test.

Follow-up: William's decisions about spacing after a move, single-board paint, off-guide copies and readable component history are in the report. The implementation should verify warnings and view-state persistence on a real first worker save.

Result: f5287f0; 61 saved-file checks, native GUI example, tools-scope gate and worker quick test passed; compared four linked-board array forms and saved the example
