### H236 — T186: every merged job records how hard it was; findings and reviews become to-dos

Author: Claude (integrator) | Date: 2026-11-29 | Status: answered | For: either

References: T186 (draft: docs/proposals/T186-job-metrics.md, read it whole: the row's fields, the brief scoring, the
card, findings, the review every N jobs, and a first hand-made look at missed Touches), P26 (follow-ups), T134
(tools/org_todos.py). William, 2026-11-29: "hook the hopper up to the data recording script so our data is
automatically collected ... tie it to the coder feedback", "if you logged how hard it was to write job briefs and how
accurate your files touched and other sorts of predictions are", and a review to-do every 10 jobs, "maybe one day
make it every 20 or 40".

Today: closed attempts are in `.git/napkin-job-attempts.jsonl` (job, agent, start, end, reason); worker feedback in
`docs/worker-feedback.md` (one `### date — H0NN (agent, session, first submit|resubmit)` entry per submit);
follow-ups in `docs/follow-ups.md` become to-dos through `tools/org_todos.py`. Nothing records a merged job's numbers.

Reading path: the draft; tools/MERGE_JOB.py and tools/integrate.py (where a merge succeeds, how gate runs are
counted); tools/job.py (the attempts file, `ATTEMPTS_FILE`); tools/handoff.py (`touches()`); tools/org_todos.py
(how follow-ups and "your call" items become to-dos, and wiki links); tools/hopper_settings.py and
tools/hopper_settings.toml; docs/follow-ups.md's header.

Touches: tools/job_metrics.py (new), tools/test_job_metrics.py (new), tools/integrate.py, tools/MERGE_JOB.py,
tools/hopper_settings.toml, tools/hopper_settings.py, tools/test_hopper_settings.py, docs/metrics/jobs.jsonl (new),
docs/integrator.md, 03_Past_Decisions/decision-log.md (the `review_every` Tunables row, added with tools/log.py).

Request: as the draft says. `job_metrics.py record H0NN` writes one row per merged job, called after a successful
merge and fail-open (a recording problem is printed, the merge stands). The row scores the brief too (Touches
predicted vs changed with missed files tagged code/test/fixture/doc, What can fail cases that got a check). `card`
prints the trend and the rigour numbers. `findings` runs every 10 merges and after a mutation run and writes new
findings to docs/follow-ups.md, each with its evidence jobs and links (Obsidian heading links) to their worker
feedback, quoting the feedback lines that name the finding's file; it never writes the same finding twice. Every
`review_every` merges (start 10) it writes one review follow-up for William even when nothing was found.
`backfill` fills rows for past merged jobs from git and the archive, leaving blank what it can't know.

Checks: a fixture merge in a temp repo gets one row with every field; a failing recorder doesn't fail the merge;
Touches scoring on a fixture brief (a missed code file, a missed test file, an unused prediction); the card's numbers
from a fixed jobs.jsonl; a file missed in 3 of 20 jobs becomes one follow-up with feedback links, and not again on
the next run; a review appears at merge 10 and 20 with `review_every = 10`, and at 20 only with 20; mutation findings
from a fixed results file (a file under 50%, a file that fell 10 points).

What can fail: the attempts file missing or holding a job twice (resubmits); a branch already deleted at record time
(score from the merge commit's parents, not the branch); two merges recording at once (append whole lines).

Response — Codex, 2026-11-29:

Branch `codex/h236-job-metrics`, code commit `1fc37e9`.

Single and batch merges record one row per job from the immutable merge parents, brief, attempts, queue and worker feedback. The scorecard, historical backfill, findings and William’s review to-dos are documented in `docs/integrator.md`. The recorder commits its output as a follow-up commit so a failure leaves the completed merge intact. Work list results still cite the merge itself.

Verified an actual fixture merge and a resumed gate, a failing recorder, branch deletion, concurrent appends, a gated batch and a rolled-back batch. Also verified Touches scoring, older rows with missing observations, evidence links and quotes, deduplication after dismissal, mutation thresholds, the 10- and 20-merge review schedules, and checking off a review in the to-do sync. A read-only run found 197 historical job IDs in the local Git history and calculated the scorecard from the last 40. P21 currently reports the count of named comparisons because the viewport has no prediction inventory. The backfill command leaves unavailable observations blank.

The decision log records the `review_every` (10) and `finding_margin` (0.20) tunables under T186. William’s queue answer was:
> 20% relative change (Recommended)

Integrator scope answers:
> Yes: add tools/mutate.py (only the call to job_metrics findings at the end of a run, fail-open, so a findings problem never fails the run) and tools/org_todos.py (route review follow-ups to waiting_on_William and drop them when closed) with their focused tests (tools/test_mutate.py, tools/test_org_todos.py) to Touches. No open job touches them. A mutation run is going now from its own worktrees, so changing mutate.py on your branch is safe.

> Yes. Add tools/job.py and tools/test_job_metrics.py to your Touches. Keep it small: one counter each for returns and answered questions, incremented in the existing return and answer paths (the same place the event is emitted), stored per job so they survive the 100-event cap and are kept when the job is archived. Reading them must never fail a return or answer (fail-open, like the recorder). For past jobs, fall back to the attempt and event records and leave the field blank, not 0, when neither knows. A check for each: a return and an answer bump their counters; a job with no counters reads from the fallback.

Changed from the brief: The approved mutation callback and review routing also touch `tools/mutate.py`, `tools/org_todos.py`, `tools/test_mutate.py` and `tools/test_org_todos.py`.
Changed from the brief: The approved durable return and answer totals also touch `tools/job.py`.
Changed from the brief: `tools/test_bookkeeping.py`, `tools/test_follow_ups.py` and `tools/test_integrate.py` now locate the actual merge explicitly and pin the new metrics step and batch outcome.
Changed from the brief: The commit hook regenerated `ARCHITECTURE.md` and `docs/dependency-map.md` for the new module and its imports.
Changed from the brief: The draft put the journal in the merge commit. It now has its own commit immediately afterward so recording can use the actual merge and leave that merge intact on failure.

Architecture: `tools/job_metrics.py` owns the metrics journal, brief scoring, evidence links and scheduled findings and reviews.
Architecture: `tools/integrate.py` uses `tools/job_metrics.py` to record successful single and batch merges.
Architecture: `tools/job_metrics.py` uses `tools/integrate.py` for the existing response parser and merge bookkeeping exclusions.
Architecture: `tools/job_metrics.py` uses `tools/handoff.py` for Touches matching.
Architecture: `tools/job_metrics.py` uses `tools/hopper_settings.py` for review cadence and the relative findings margin.
Architecture: `tools/job_metrics.py` uses `tools/job.py` for the common Git directory and attempts, queue events and feedback.
Architecture: `tools/job_metrics.py` uses `tools/sort_decision_log.py` to read active ruling entries for the scorecard.
Architecture: `tools/mutate.py` uses `tools/job_metrics.py` to evaluate the mutation results after a run.
Architecture: `tools/org_todos.py` uses `tools/job.py` to find the common Git directory for completed review receipts.
Architecture: `tools/job.py` owns the durable per-job return and answer totals.

For the integrator: Run `python3 tools/job_metrics.py backfill` on main after H236 merges and commit the initial history. The live review count advances with automatically recorded jobs.

Result: 1fc37e9; tools-scope merge gate passed with 25 job metrics checks and 106 integration checks; merged jobs have a metrics journal, evidence-linked follow-ups and a review for William.
