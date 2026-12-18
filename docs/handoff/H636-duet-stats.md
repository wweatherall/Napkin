### H636 — Coder stats: the Duet PRs as their own coder (T407)

Author: opus-integrator | Date: 2026-12-18 | Status: open | For: medium
Kind: fix
Item: T407
Completes: T407
References: T407, T406, T186

Today (2026-12-18): William ran 15 jobs as GitHub pull requests from Claude Code on the web through Duet
(PRs #1–#15, merged 2026-12-16/17; `gh pr list --state all`). docs/metrics/jobs.jsonl doesn't see them as one coder:
- H600, H605, H610 (PR #3), H615 (PR #2) and H616 have no agent or model; H601 (PR #1) says agent gemini with model
  gpt-6.2-sol. H611 (PRs #8, #9) says Opus 5.5.
- PRs with no H id have no row at all: #4 test gate, #5 links module, #6 reference models, #7 deletion probe,
  #10 T345 ÷2 to a face, #11 units probe, #12 tape links, #13–#15 assembly mode.
- H619's origin "T345 (PR #10, 1f3570fa) design" names no job, so the fault counts nowhere.
Touches: tools/job_metrics.py, tools/integrate.py, tools/test_integrate.py, docs/metrics/jobs.jsonl

Request:
- A coder name for this route, `duet` (Claude on the web; its model as the PR's session reports it, if findable,
  else "unknown (duet)"), shown as its own line in the review's model tables.
- A way to record a merged PR as a row: `job_metrics.py record-pr <number>` (gh for merge commit, files, size,
  dates; the H id from the title/body when there is one, else `PR<number>` as the job id). Backfill #1–#15; fix the
  rows above rather than adding duplicates where an H id row exists.
- Origins that name a PR ("PR #10") count against that PR's row.
- Say in the response what the review's tables show for duet afterwards.
- Tests in tools/test_integrate.py for record-pr, the PR origin and the model label.
