### H563 — The metrics review shows cost per job by model, and how the random jobs compare (T370)

Author: opus-integrator | Date: 2026-12-13 | Status: answered | For: medium

Item: T370
Completes: T370
Kind: tooling
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: William, 2026-12-13: "The random every 10 or so can help us see if we're missing out on anything. Does it
come back with like reporting what the average is and how it compares to the average for weekly quota burn?" His
rate (T369): "15 minutes a bug, and my time is worth $50/hour" ($12.50 a bug). Today the review every
`review_every` merges (`job_metrics.py`, the `metrics-review-` follow-up) compares the last 10 jobs with the 10 before
on files, returns, departures and minutes only. Fields it can use, all in `docs/metrics/jobs.jsonl` since H558-H560:
`model`, `score`, `routed` (`random`/`rule`), `quota_weekly`, `origins` (H559), `app_lines_added`. H561/H562's per-job
tables (`probes/H561-cost-per-lasting-job/`, `probes/H562-william-time/`) hold the history before then.

Touches: tools/job_metrics.py (the review and `card`), tools/hopper_settings.toml and tools/hopper_settings.py (two
settings under `[metrics]`), tools/test_integrate.py

Request:
1. Settings under `[metrics]`: `william_minutes_per_bug = 15`, `william_dollars_per_hour = 50`, and
   `plan_dollars_per_month = 200` (one figure for every agent's plan for now), checked by `hopper_settings.py`.
2. A per-model table in the review and in `card`, over all jobs so far (H200 on, history from H561/H562's tables
   where `jobs.jsonl` lacks it) and over the last `review_every`: jobs, weekly quota per job (and the all-model
   average beside it), bugs traced back to it (`origins`, causes `coder`/`brief`; H562's items for history), William's
   cost per job, quota cost per job in dollars, total per job. Split by Touches tier (0-1, 2-3, 4-5) where n allows;
   show n always.
3. The random jobs: each randomly routed job since the last review, its model, tier, quota, bugs so far, and the
   average of its tier's rule-routed jobs beside it; then, per model, its random jobs' running average against its
   tier's average. A line naming any model whose random jobs beat the tier's routed average on total cost per job
   with n >= 3 ("worth a look: Luna on 0-1, $0.40 vs $0.79, n=4").
4. The review's line in William's to-dos stays short: the totals per model and that "worth a look" line; the tables
   go in the follow-up body.
5. Bugs found after a review are counted at the next one (origins arrive with later fix jobs); say so in the table.
6. Tests on made-up rows: the averages, the dollar sums, the random comparison and the "worth a look" line.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`; `python3 tools/job_metrics.py card` prints the new table.

Result line: the per-model totals the review prints today, and the first "worth a look" line if any.

Response — gemini, 2026-12-13:
Added the `[metrics]` cost settings (`william_minutes_per_bug = 15`, `william_dollars_per_hour = 50`, `plan_dollars_per_month = 200`) to `tools/hopper_settings.toml` and validation/printing to `tools/hopper_settings.py`. Updated `tools/job_metrics.py` (`card` and `FollowUps.review`) to merge `jobs.jsonl` with `probes/H561-cost-per-lasting-job/per_job_lasting_cost.csv` and `probes/H562-william-time/items_william_time.csv` for H200+ history, compute per-model and per-tier (`0-1`, `2-3`, `4-5`) weekly quota, bugs (`coder`/`brief` origins + H562 items), William's cost, quota cost in dollars, and total cost per job, report randomly routed jobs since the last review and running averages against their tier's rule-routed average (emitting `worth a look: ...` when `n >= 3`), keep the `metrics-review-` to-do headline short (totals per model + `worth a look`) with tables and the delayed-origins note in the body, and added made-up-row tests in `tools/test_integrate.py`.

Changed from the brief: none.
From FreeCAD: none (tools-only change).
Result: `tools/TEST_YOUR_CODE_FAST.sh` passed all 16 tools suites (`INTEGRATE TESTS: 202 passed, 0 failed`), `python3 tools/job_metrics.py card` prints the new tables, and today's last-10 review totals are `Hydrogen $0.57 (n=7), Neon $0.87 (n=2), unknown — (n=1)` (no `worth a look` line yet).
