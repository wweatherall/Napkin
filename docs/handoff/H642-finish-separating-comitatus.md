### H642 — Finish separating comitatus from Napkin: org records move, stale tool paths fixed (T421)

Author: opus-integrator | Date: 2026-12-19 | Status: answered | For: large | Builds on: H641
Kind: tooling
Item: T421
Completes: T421
References: T330, T420, P17, P98

Today (2026-12-19): the T330 move left these in Napkin on purpose (they are written in the same commits as code,
so moving them changes how every job merges): BOARD.md and its job table, `docs/handoff/` and
`docs/handoff-archive.md`, `docs/metrics/jobs.jsonl`, `docs/worker-feedback.md`, `docs/follow-ups.md`, the org-only
Work items in Napkin's decision log, and the org proposals in `docs/proposals/`. About 40 Napkin files still name tools
that left `tools/` (most in `docs/proposals/` and `probes/`; also `tests/kill_matrix.json`, `tests/dense_tree_draft.json`,
`tools/test_test_scope.py`, `tools/test_featuretest.py`, `probes/README.md`). William, 2026-12-19: make the jobs to
finish the migration.
Touches: BOARD.md, docs/handoff-archive.md, docs/metrics/jobs.jsonl, docs/worker-feedback.md, docs/follow-ups.md,
(not docs/proposals: a whole folder, org proposals sorted from app ones), probes/README.md, tests/kill_matrix.json, tests/dense_tree_draft.json, tools/test_test_scope.py,
tools/test_featuretest.py, 03_Past_Decisions/decision-log.md, (not 03_Past_Decisions/work: the org-only items, found by the job),
comitatus/09_Tools/engine/*, comitatus/09_Tools/*, comitatus/05_Jobs/*, comitatus/03_Past_Decisions/*
(integrator, 2026-12-19: part (a) only, the records-path helper and the re-runnable move script, not applied; part (b) is briefed after)

Request:
- The job board, briefs (open and archived), job stats, worker feedback and follow-ups live in comitatus, kept per
  code base (e.g. `05_Jobs/Napkin/`), and every engine tool reads and writes them there. A Napkin clone alone builds,
  runs and tests as before.
- Decide (and say in your response) how a job's records reach comitatus without a commit per bookkeeping step: the
  same merge that lands the code lands its records (H641's two-repo merge), and claims, heartbeats and other
  live job state stay out of git if they can (P25-style files under .git or the engine's own state folder).
- Org-only Work items move to comitatus's decision log with their IDs kept; Napkin's index stops listing them.
  Org proposals move to comitatus. App ones stay.
- Fix every live reference to a moved tool in Napkin. Leave decision records, archived briefs and old probes'
  write-ups as written (they are history), except where a test or tool reads the path.
- One-time move: write it as a re-runnable script (or extend `09_Tools/MOVE_A_CODE_BASES_TOOLS.py` and its manifest),
  so if main moves on before merging, the integrator re-runs it rather than merging by hand. Delete what it replaces.
- Run with the hopper idle. Check: take a job, submit, review, merge, archive, the board, the digest, William's page
  render, coder start and integrator start, all from the new places.
- When done, mark T330 done.

Response (claude, 2026-12-19; integrator's scope answer: part (a) only, Touches widened to comitatus engine/05_Jobs/03_Past_Decisions, T330 left for (b)):
- Branch claude/h642-finish-separating-comitatus here; comitatus companion branch of the same name (commit 7fe402c) needs the two-repo merge.
- Comitatus: new `09_Tools/engine/records.py` names every job record (brief folder, archive, BOARD.md, worker feedback, follow-ups, jobs metrics) with `rel`/`path`/`handoff_rel`/`in_handoff` helpers and an `IN_ORG` flag; still pointing at Napkin's locations, so no behaviour change. handoff, follow_ups, job, job_metrics, brief_touches, integrate, number_ids, reading_cost, sort_decision_log, startup, org_todos read the names from it instead of string literals. test_handoff copies records.py into its scratch engine. New `09_Tools/MOVE_A_CODE_BASES_RECORDS.py` (+ test, 12 checks, + README line): dry run, `--try` (clones both repos' main, moves, checks every file byte for byte, source gone, records.py flipped, second run is a no-op: 9 files, 0 problems on the real Napkin), `--apply` (not run). Comitatus tests 14 green (run in a clone with my files laid over main; the companion worktree itself can't run them, it has no code base beside it).
- Napkin: stale references to moved tests/tools fixed in tests/kill_matrix.json, tests/dense_tree_draft.json, tests/test_inventory.json (rows for the four moved test files), tools/test_test_scope.py (fixtures now name tools that stayed), probes/README.md. Quick test green (1670). The ~40 files in docs/proposals/ and old probe write-ups were left (history, or moving in (b)).
- How records will reach comitatus (design approved): brief edits in the job's comitatus companion worktree, landing in the same two-repo merge (H641); claims, heartbeats and other live state in the engine's queue state, not git.

What part (b) must do:
1. Run `python3 09_Tools/MOVE_A_CODE_BASES_RECORDS.py Napkin --apply` with the hopper idle (moves the 9 record files to comitatus `05_Jobs/Napkin/`, flips records.py: IN_ORG = True, names under 05_Jobs/Napkin/), then commit in both repos. The flip alone is not enough: the engine's git calls (`git show main:<record>`, `git diff base branch -- <records>`, `git add`, `ls-tree`, `log --diff-filter=A`, the pre-commit hook's `docs/handoff/` and BOARD.md greps, job.py's commit of worker-feedback, integrate's BOARD.md conflict settling and follow-ups append, number_ids' brief renaming) run in the code base's repo with a code-base-relative path. They need a small `records.git(root, ...)` that runs in comitatus (the companion worktree for a job's branch, main for main) when `IN_ORG`. Those call sites are the ones using `handoff.FOLDER`, `handoff.ARCHIVE`, `job.BOARD`, `job.FEEDBACK_FILE`, `follow_ups.FILE` and startup/org_todos' `main:` reads.
2. Org-only Work items (03_Past_Decisions/work/) and org proposals (docs/proposals/, sorted from app ones) move to comitatus; neither is touched here. docs/proposals/ still names ~40 moved tool paths; fix them as they move.
3. Rewrite job.py's `make_companion` condition so every job gets a companion (its brief lives there), BOARD generation and 05_Jobs/<name>.md links (`../08_Code_Bases/<name>/docs/handoff/`) point at the new place, and the engine tests' scratch repos (test_integrate, test_handoff, test_job_digest, test_sweep) lay records out the new way.
4. Mark T330 done.

Changed from the brief: Completes: T421 only and Touches widened (integrator, 2026-12-19). Not done, by the integrator's split: the move itself, org Work items, org proposals, T330, the end-to-end check from the new places.
Result: 7fe402c (comitatus) + Napkin branch; quick test 1670 passed, 0 failed; comitatus tests 14 green in a clone; MOVE_A_CODE_BASES_RECORDS --try 9 files, 0 problems; not tried: a real take/merge with the helper (it changes no behaviour).
