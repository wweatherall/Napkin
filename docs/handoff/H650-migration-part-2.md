### H650 — Finish the migration, part 2: the rest of the call sites, the move applied, org items and proposals, T330 done (T425)

Author: opus-integrator | Date: 2026-12-19 | Status: open | For: large | Builds on: H648
Finishes: H648
Kind: tooling
Item: T425
Completes: T425, T330
References: T330, T421, T424, H642, H645, P17, P25, P98, C14

Today (2026-12-19): H648 (comitatus edc029a) added `records.org_root(root)`, `records.git(root, ...)`, `records.path`,
`records.is_record` and `records.home`. handoff.py, job.py, startup.py, number_ids.py and integrate.py's answered-brief
reads (`rec_view`) go through them, `make_companion` makes a companion for every job once `IN_ORG`, and the comitatus
half of a merge now runs before numbering and archiving. `IN_ORG` is still False and nothing has moved. H648's
response lists what it left; this is that list, the rest of H648's brief (in `docs/handoff-archive.md` under H648).
Jobs land as one squashed commit per repo (H645, first real run on H648: it worked). William, 2026-12-19: "finish
off the migration". This job finishes it: do all of it, and only stop early for something you can't decide.
Touches: comitatus/09_Tools/engine/records.py, comitatus/09_Tools/engine/job_metrics.py,
comitatus/09_Tools/engine/org_todos.py, comitatus/09_Tools/engine/integrate.py, comitatus/09_Tools/engine/job.py,
comitatus/09_Tools/engine/handoff.py, comitatus/09_Tools/engine/startup.py, comitatus/09_Tools/engine/number_ids.py,
comitatus/09_Tools/engine/test_integrate.py, comitatus/09_Tools/engine/test_handoff.py,
comitatus/09_Tools/engine/test_job_digest.py, comitatus/09_Tools/engine/test_sweep.py,
comitatus/09_Tools/MOVE_A_CODE_BASES_RECORDS.py, comitatus/09_Tools/engine/README.md, comitatus/AGENTS.md,
comitatus/02_Habits/REMEMBER_WHO_YOU_ARE.py, AGENTS.md, BOARD.md, docs/handoff-archive.md, docs/metrics/jobs.jsonl,
docs/worker-feedback.md, docs/follow-ups.md, 03_Past_Decisions/decision-log.md,
(not comitatus/09_Tools/engine/hooks: the pre-commit hook's record greps),
(not comitatus/05_Jobs/Napkin: the records' new home, made by the move script),
(not comitatus/03_Past_Decisions: org-only Work items arriving, IDs kept, with its index),
(not comitatus/docs/proposals: org proposals arriving),
(not 03_Past_Decisions/work: the org-only items leaving, found by the job),
(not docs/proposals: org proposals leaving, sorted from app ones),
(not docs/handoff: the brief folder leaving)

Request:
- The call sites H648 left, onto `records`: job_metrics.py (its `root / ARCHIVE` paths and git calls on code-base
  paths), org_todos.py, the pre-commit hook's `docs/handoff/` and BOARD.md greps, `job.board`'s `05_Jobs/<name>.md`
  links, and integrate.py's `settle_board` and `settle_follow_ups` (they still read the board and follow-ups through
  the code base's `HEAD`, `base` and `branch`).
- The engine tests' scratch repos lay records out the new way (and the old way still passes until the flip, if
  that's cheap; otherwise test the new way only).
- Apply the move: when the code is ready, ask the integrator to stop the hopper (don't stop it yourself), then
  `python3 "$COMITATUS"/09_Tools/MOVE_A_CODE_BASES_RECORDS.py Napkin --try`, then `--apply`. Say in your response
  exactly what the integrator must do at merge if main moved on (re-run the script, which is the point of it).
- Org-only Work items move from Napkin's `03_Past_Decisions/work/` to comitatus's with their IDs kept; Napkin's index
  stops listing them. Org proposals move from `docs/proposals/` to comitatus; app ones stay. Fix the moved-tool paths
  in the proposals as they move.
- Napkin's and comitatus's AGENTS.md say where the board and briefs are. The board stays on GitHub for remote agents
  (through comitatus's origin).
- A Napkin clone alone still builds, runs and tests.
- Check, all from the new places: take a job, submit, review, merge (one commit per repo), archive, the board, the
  digest, William's page render, coder start and integrator start. Then mark T330 and T425 done.

Reading path: `records.py` (`org_root`, `git`, `path`, `IN_ORG`) → H648's call sites in `job.py` and `handoff.py` (the
model to follow) → `job_metrics.py` and `org_todos.py` (left) → `integrate.py` `settle_board`, `settle_follow_ups`,
`rec_view`, `MERGE_STEPS` → the hook in `09_Tools/engine/hooks/` → `MOVE_A_CODE_BASES_RECORDS.py` (what `--apply`
moves and flips).
