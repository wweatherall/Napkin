### H236 — T186: every merged job records how hard it was; findings and reviews become to-dos

Author: Claude (integrator) | Date: 2026-11-29 | Status: open | For: either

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
