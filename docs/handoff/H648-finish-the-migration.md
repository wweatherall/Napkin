### H648 — Finish the migration: the job records move to comitatus, org items and proposals follow, T330 done (T425)

Author: opus-integrator | Date: 2026-12-19 | Status: open | For: large | Builds on: H642, H645
Kind: tooling
Item: T425
Completes: T425
References: T330, T421, T424, P17, P25, P98, C14

Today (2026-12-19): H642 (part a) added `comitatus/09_Tools/engine/records.py`, the one place that names every job
record (brief folder, archive, BOARD.md, worker feedback, follow-ups, job stats), with `IN_ORG = False`, and the
re-runnable `comitatus/09_Tools/MOVE_A_CODE_BASES_RECORDS.py` (`--try` passed with 9 files and 0 problems, never
applied). Since then H645 changed how a job lands: each job is ONE squashed commit per repo (its steps kept as
`refs/merged/<branch>`), the unblock, result and metrics steps amend that commit, claims are the job's branch pushed
to origin, and generated pages (`06_To-dos`, `05_Jobs/*.md`, `reading_cost.json`) are git-ignored. The agents'
`Log.md` and `Journal.md` stay in git, batched (C14). H642's response lists what part (b) must do (in
`docs/handoff-archive.md` under H642, "What part (b) must do"); this is that job. William, 2026-12-19: "finish off
the migration".
Touches: comitatus/09_Tools/engine/records.py, comitatus/09_Tools/engine/handoff.py, comitatus/09_Tools/engine/job.py,
comitatus/09_Tools/engine/integrate.py, comitatus/09_Tools/engine/job_metrics.py, comitatus/09_Tools/engine/follow_ups.py,
comitatus/09_Tools/engine/number_ids.py, comitatus/09_Tools/engine/startup.py, comitatus/09_Tools/engine/org_todos.py,
comitatus/09_Tools/engine/brief_touches.py, comitatus/09_Tools/engine/sort_decision_log.py,
comitatus/09_Tools/engine/test_integrate.py, comitatus/09_Tools/engine/test_handoff.py,
comitatus/09_Tools/engine/test_job_digest.py, comitatus/09_Tools/engine/test_sweep.py,
comitatus/09_Tools/MOVE_A_CODE_BASES_RECORDS.py, comitatus/09_Tools/engine/README.md,
comitatus/02_Habits/REMEMBER_WHO_YOU_ARE.py, comitatus/AGENTS.md,
BOARD.md, AGENTS.md, docs/handoff-archive.md, docs/metrics/jobs.jsonl, docs/worker-feedback.md, docs/follow-ups.md,
03_Past_Decisions/decision-log.md,
(not comitatus/09_Tools/engine/hooks: the pre-commit hook's record greps, found by the job),
(not comitatus/05_Jobs/Napkin: the new home of the records, made by the move script),
(not comitatus/03_Past_Decisions: org-only Work items arriving, IDs kept, with its index),
(not comitatus/docs/proposals: org proposals arriving),
(not 03_Past_Decisions/work: the org-only items leaving, found by the job),
(not docs/proposals: org proposals leaving, sorted from app ones),
(not docs/handoff: the brief folder leaving)

Request:
- Apply the move with the hopper idle: `python3 "$COMITATUS"/09_Tools/MOVE_A_CODE_BASES_RECORDS.py Napkin --try` again
  first (main has moved), then `--apply`, which moves the records to comitatus `05_Jobs/Napkin/` and flips records.py
  to `IN_ORG = True`. Say in your response when you need the hopper stopped: ask the integrator, don't stop it
  yourself.
- Add `records.git(root, ...)` that runs a git call on a record in comitatus when `IN_ORG` (the job's comitatus
  companion worktree for a job's branch, comitatus main for main), and use it at every call site H642 listed:
  `git show main:<record>`, `git diff base branch -- <records>`, `git add`, `ls-tree`, `log --diff-filter=A`, the
  pre-commit hook's `docs/handoff/` and BOARD.md greps, job.py's worker-feedback commit, integrate's BOARD.md conflict
  settling and follow-ups append, number_ids' brief renaming, and startup/org_todos' `main:` reads.
- Every job gets a comitatus companion (its brief lives there now): rewrite job.py's `make_companion` condition.
  The two-repo merge (H641) and H645's squash then land a job's code and its records in one commit per repo.
- Org-only Work items move from Napkin's `03_Past_Decisions/work/` to comitatus's with their IDs kept; Napkin's index
  stops listing them. Org proposals move from `docs/proposals/` to comitatus; app ones stay. Fix the moved-tool
  paths in the proposals as they move (about 40 files still name tools that left `tools/`).
- BOARD.md generation and the `05_Jobs/<name>.md` links point at the new place. The engine tests' scratch repos lay
  records out the new way.
- Napkin's AGENTS.md and comitatus's AGENTS.md say where the board and briefs are now. The board must still be on
  GitHub for remote agents (comitatus's origin is fine; say where in AGENTS.md).
- A Napkin clone alone still builds, runs and tests as before.
- Check, all from the new places: take a job, submit, review, merge (one commit per repo), archive, the board, the
  digest, William's page render, coder start and integrator start. Then mark T330 done.

Reading path: `records.py` (the names and `IN_ORG`) → `MOVE_A_CODE_BASES_RECORDS.py` (what `--apply` moves and flips)
→ `handoff.py` (brief folder and archive reads) → `job.py` `make_companion` and the claim/submit path → `integrate.py`
`check_companion`, `merge_companion`, `begin_merge`, `squash_commit`, `commit_companion`, `push_main` (who commits
records, and in which repo) → `number_ids.py` (brief renaming at merge).
