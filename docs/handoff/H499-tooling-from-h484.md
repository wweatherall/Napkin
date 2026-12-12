### H499 — Tooling: five fixes from H484's digest and today's merges

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

Kind: tooling
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: H484 (digest), H458, H459, H475, H473, H479, H481, H482; G15, C07.

Touches: tools/job.py, tools/gate.sh, viewport/tests/harness.gd, viewport/tests/quick/polygon.gd,
tools/codex_tokens.py (new), tools/count_kind_tests.py (new), probes/H482-codex-onboarding/codex_tokens.py

Request:
1. A claim whose worktree was forked before its last dependency merged fast-forwards to that merge (or forks from it),
   and says which commit it is on. Codex hit a stale fork twice (H458, H459).
2. `harness.commit_and_wait(...)`: commit an op and wait for FreeCAD's answer, so a quick check can't leak a late answer
   into the next section (H475's likely cause of H473's "no face"). Use it in polygon.gd's tilted checks.
3. Promote `probes/H482-codex-onboarding/codex_tokens.py` to `tools/codex_tokens.py <job>`: a Codex job's steps, context
   growth and cost split, so the integrator can check one without a measure job.
4. `tools/count_kind_tests.py [<commit>]`: kind tests per worker file with H492's grep, so the next column jobs report
   before and after the same way.
5. The merge gate missed a break: H479 changed `viewport/worker_process.gd`, and `tools/test_freecad_user_cfg.py` (which
   drives worker_process.gd in Godot) wasn't run, so main failed it until the integrator fixed the test (0f1daf84).
   Make the gate's test selection know that test covers worker_process.gd, and find other tools tests that load
   viewport or worker files from inside their text (`load("res://...")`, a path string) and map them too.

What can fail:
- A claim on a job whose dependency merged after the fork starts on that merge.
- A change to worker_process.gd selects test_freecad_user_cfg.py at merge.

Checks: tools quick lane.

Result line: what each does.

## Response (claude, claude/h499-tooling-from-h484, 4783e080)
Result:
1. `job.py` take: `sync_to_dependencies` finds each dependency's newest merge on main (branch name in the merge subject), fast-forwards a new fork that lacks it, and prints `on <sha> <subject>` (a note if it can't fast-forward). Returned jobs are left alone.
2. `harness.commit_and_wait(callable)`: runs the commit, returns the op as sent, waits for FreeCAD's answer. polygon.gd's tilted checks use it (the `m.doc.ops.back()` reach-through there is gone).
3. `tools/codex_tokens.py JOB...`: promoted from the probe (git mv); finds the usage log through the git common dir, says so when no rollout exists.
4. `tools/count_kind_tests.py [<commit>]`: H492's grep per non-test worker file; with a commit prints before (commit) / after (HEAD) / change. Now: 293 in 22 files.
5. gate.sh: any tools/test_*.py naming a viewport/worker file (path string or `res://`) now covers it, so worker_process.gd selects test_freecad_user_cfg.py; the viewport-test fallback for unmapped viewport files still applies.
Tests: quick green (1271 + features). Sync was smoke-tested by hand, not by a test; the gate mapping was checked by regex on the test file only (not a full gate run).
