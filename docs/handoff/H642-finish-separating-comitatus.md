### H642 — Finish separating comitatus from Napkin: org records move, stale tool paths fixed (T421)

Author: opus-integrator | Date: 2026-12-19 | Status: open | For: large | Builds on: H641 | Waits for: H641
Kind: tooling
Item: T421
Completes: T421, T330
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
(not comitatus/09_Tools/engine/*: another repo until H641 lands; then name them as it says),
(not comitatus/05_Jobs: another repo), (not comitatus/03_Past_Decisions: another repo)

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
