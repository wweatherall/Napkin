### H380 — Worker tooling from the H379 digest: four fixes

Author: Claude (integrator) | Date: 2026-12-08 | Status: answered | For: small

References: docs/handoff-archive.md H379 (the digest), docs/worker-feedback.md entries for H361, H362, H370, H371.

Today: (1) `tools/job.py` `take` (~line 712) starts a job stacked on a done branch from that branch (`base_ref`), so a
brief or file committed on main after that branch forked is missing from the worktree (H371's take crashed with
FileNotFoundError on its own brief until `git merge --ff-only main`). (2) `viewport/tests/harness.gd` `_fresh` (~line
265) resets the kept variants of rect, arc and push by hand, so a quick section can leak another tool's variant
(Fillet's profile cut/add, Line's Curve, Rotate, Move's copy) into the next (H361 hit it three times). (3)
`worker/test_op_contracts.py` swallows the exception when its sample maker (`_prepare_op`) raises, with no op named,
and doesn't know the Direction and finite-number field kinds (H370 had to add Direction). (4) Nothing catches a tool
calling a `ctx.<capability>.<method>` that its capability (viewport/tool_context.gd, `ALLOW` in
viewport/test_tool_context.gd) doesn't provide until the window runs it (H361, H362).

Reading path: job.py `take` from `base_ref = "main"` to the `worktree add`; harness.gd `_fresh`; each tool's `VARIANTS`
and `set_variant`; test_op_contracts.py `_prepare_op` and its kinds; tool_context.gd and test_tool_context.gd `ALLOW`.

Touches: tools/job.py (`take`), viewport/tests/harness.gd (`_fresh`), worker/test_op_contracts.py,
viewport/test_tool_context.gd.

Request:
1. `take`: when a job starts from a done branch, merge main into the new branch at once (as integrate.py does on a
   conflict, H334); on a conflict, start from main instead and say so. Main's briefs and files are then always there.
2. `_fresh` resets every tool's kept variant from one list built from the tools' `VARIANTS` (their first entry), so
   a new tool with variants is covered without editing the harness.
3. test_op_contracts.py prints the traceback and names the op when `_prepare_op` raises, and its sample maker knows
   Direction and finite-number fields.
4. A check in test_tool_context.gd: scan `viewport/tools/*.gd` for `ctx.<cap>.<method>` and fail, naming the file and
   line, when the method isn't in that capability's `ALLOW`.
Checks: the quick test and feature tests pass; item 4 fails when you add a bad call to a tool (then take it out).

Result line: one line per item.

Kind: tooling
Brief effort: files_read=4 questions=0 revisions=0 full=false

Result:
1. take: on a conflict with main, the stacked worktree is rebuilt from main alone and the note says so (job.py). The merge of main on a clean stack already existed; not exercised by a test (workflow tools get none).
2. harness `_fresh` resets every tool's variant to its first VARIANTS entry from one loop. Viewport lanes were skipped (screen in use until 17:00): not run in a window.
3. test_op_contracts: `_prepare_op` prints the traceback naming the op; sample maker knows "finite number"/"finite-number" (Direction was already there). 428 pass.
4. test_tool_context.gd scans tools/*.gd for `ctx.<cap>.<method>(`; a planted `ctx.pick.bogus_call` failed with file:line, then removed. 220 pass.
Changed from the brief: none.

Response: branch claude/h380-worker-tooling-h379; all four items done (see Result). Tests: quick test pass (features all pass; viewport lanes skipped, no windows until 17:00). Open: harness `_fresh` change not run in a window.
