### H-new-1 — Result contracts: what move, copy, make-unique and fits must leave behind

Author: Claude (integrator) | Date: 2026-12-05 | Status: open | For: large

Completes: T232

References: T232 (agreed by William 2026-12-03, G18: design first, tests second); H189 and H298 (op `CONTRACT`s
say what an op's fields are and which ids it makes and refers to: the input side; this job adds the result side);
the architecture review William went through 2026-12-04 (one definition per fact, checked everywhere it matters);
I08 and worker/model.py `check_result` (the rejections FreeCAD's answer is judged by today); `tools/mutate.py`.

Today: the nightly mutation run (`scratch/mutation/results.jsonl` in the main checkout) changes one thing in the
code and sees whether any test notices. In worker/move.py 387 changes survive (op_make_unique 90, op_move 78,
move_cut 63, op_make_component 32, copy_assembly_mirror 29) and in worker/plane_fit.py 695 (update 116,
_source_frame_and_profile 77, _frame_to_world 42, apply 40). Most survive because the tests check that an op ran,
not that its result is the one promised. The promises are short and can be stated once:
- move: every moved board's world shape is its old one moved exactly by the offset (and rotated, for a rotation);
  nothing else moves (the scenario invariant "nothing else changed" already covers the second half).
- copy (move with `new_ids`): each copy's world shape equals its source's moved by the offset; the source is unchanged.
- make-unique: the board's world shape and volume are unchanged; only its link to the source goes.
- fit, per mode (`MODES` in plane_fit.py): Slice at plane, the fitted end lies on the plane; Butt to plane and Fully
  reach plane, the board touches the target without overlapping it (common volume ~0, distance ~0), as the mode
  defines it. Fits on curved or jogged surfaces aren't built; leave them out.

Reading path: worker/op_contracts.py (how `CONTRACT`s are declared and collected); worker/move.py `op_move`,
`op_make_unique`, `move_cut`; worker/plane_fit.py `apply`, `update`, `fitted_end`; worker/scenario/context.py
`snap`, `invariants` and where a step calls them; worker/scenario/40_mirror_move.py, 99_moved.py, 97_plane_fit_refit.py,
99_fit_native.py; tools/mutate.py (how to run it on one file).

Touches: worker/op_contracts.py, worker/move.py, worker/model.py, worker/plane_fit.py, worker/scenario/context.py,
worker/test_op_contracts.py, worker/scenario/99_op_registry.py, worker/scenario/40_mirror_move.py,
worker/scenario/99_moved.py, worker/scenario/97_plane_fit_refit.py, worker/scenario/99_fit_native.py.

Request:
1. Declare each promise beside the op's `CONTRACT`, as a named check: `ensures: [...]` in the contract, naming
   functions that take (op, before, after) and return (passed, detail). `before` and `after` are what the scenario
   snapshot holds; give it each board's world shape if it doesn't already. `collect_contracts` gathers them; hello
   doesn't send them (H298's `contract_paths` stays paths only).
2. The scenario runner checks every accepted op of that type against its `ensures`, every step, as part of the
   cheap invariants, named `<op type>: <check name>`. The app doesn't run them: they are tests, not rejections
   (I08's rejections stay as they are).
3. Run `tools/mutate.py` on worker/move.py and worker/plane_fit.py before and after, and give the survivor counts
   per function in the Result line. Survivors that remain because a promise is missing from the list above: name
   them for William rather than inventing a rule.

Checks: deliberately break each promise once (move by the offset plus 1 mm; a copy one step short; a slice end
0.5 mm off the plane) and see its check fail, then put it back; the scenario lanes and the gate pass.

Result line: survivors before → after for each file; which checks exist; anything the promises didn't cover.

Brief effort: files_read=8 questions=0 revisions=0 full=false
Kind: test
