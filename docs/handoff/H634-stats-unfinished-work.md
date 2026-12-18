### H634 — Coder stats: charge unfinished work, read small quota, fix H633's row (T406)

Author: opus-integrator | Date: 2026-12-18 | Status: open | For: medium
Kind: fix
Item: T406
Completes: T406
References: T406, T186, T367, docs/follow-ups.md (metrics-review-H629)

Today (2026-12-18): the H629 metrics review (docs/follow-ups.md, `metrics-review-H629`) scores H625 as
"Haiku on 4-5 (n=1): wk 0.00%, bugs 0, total $0.00 (tier rule avg: 3.41% / $5.64)": the best large job on record.
In fact H625 (random draw, T367) did only the worker half and said so ("PARTIAL"); the integrator filed the rest as
T399/H626 and then T403/H628 (both Sonnet), whose cost lands on Sonnet. Three faults:
1. Unfinished work isn't charged to the job that left it. There is no record linking H626 and H628 back to H625.
2. `quota_weekly` comes in whole percents, so a small job reads 0.0 (H625 0.0, H628 0.0) while its `quota_5h` reads
   0.04–0.06; cheap models read as free.
3. H633's row has `departures: None` and no origins: integrate.py's review parser missed lines after a bare
   "Response (who): text" line (fixed in 97f25318, after H633 merged).
William, 2026-12-18: the random draw onto Haiku was his own experiment and stays; he wants the stats to say what
really happened.
Touches: tools/job_metrics.py, tools/integrate.py, tools/handoff.py, tools/test_integrate.py, tools/test_handoff.py,
docs/metrics/jobs.jsonl, docs/handoff-archive.md
(not tools/test_number_ids.py: numbering is unchanged)

Request:
- A brief can say which earlier job's leftovers it picks up: a header field (e.g. `Finishes: H625`), checked by
  handoff.py. At merge, record it on the row; the review then shows the earlier job with its follow-on jobs' cost
  added ("H625 + H626 + H628"), and the per-model and per-tier tables charge it to the model that left the work.
  Add the field to H626 (`Finishes: H625`) and H628 (`Finishes: H626`) in their entries in docs/handoff-archive.md and backfill the two rows.
- Also count a response that says it is partial ("PARTIAL", "not started", "Not done:") as a mark on the row, shown
  in the review next to bugs.
- Weekly quota: when `quota_weekly` reads 0 but `quota_5h` doesn't, estimate the week from the 5-hour reading (say
  how, with the ratio from rows that have both) and mark it as estimated; never show a non-zero job as $0.
- Re-record H633's row with the fixed parser (departures, origin H215 brief).
- Re-run the review numbers for H620–H629 and put the corrected line in the response, so William can compare.
- Tests in tools/test_integrate.py: the Finishes chain in the totals, the partial mark, the quota estimate.
