### H634 — Coder stats: charge unfinished work, read small quota, fix H633's row (T406)

Author: opus-integrator | Date: 2026-12-18 | Status: answered | For: medium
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

Response (2026-12-18, opus-coder, claude-walnut-1218-064617; branch claude/h634-stats-unfinished-work)

What it does:
- `Finishes: H0NN`, a header line of its own (like `Item:`), names the earlier job whose leftovers a brief picks up.
  `handoff.py check` (and the pre-commit hook's check) refuses one that names no job, the job itself or a later job.
  At merge `job_metrics.merge_row` records `finishes` on the row. The review folds a follow-on into the job it
  finishes, following the chain (H628 -> H626 -> H625), as one row "H625 + H626 + H628": quota, bugs and partial
  marks are summed and charged to that job's model, tier and routing. A window that holds only the follow-on shows
  "H626 + H628 (finishing H625)", still on Haiku. H626 and H628 carry the line in docs/handoff-archive.md.
- Partial mark: `integrate.partial_marks` finds "PARTIAL", "<is|half|part|rest> not started" and "Not done…:" in the
  response (capitals as written: lower-case "partial" is nearly always prose, 20 false hits in the archive). The row
  gets `partial: true/false` (None with no response). The review shows `partial=N` next to bugs in every table,
  and the card has a Partial column. `integrate.py review` prints the marks and says to file the rest with
  `Finishes: <this job>`, and prints a brief's own `finishes:` line. 14 jobs since H200 are marked: H332, H354–H356,
  H360–H363, H445, H478, H524, H573, H625, H626.
- Weekly quota: when `quota_weekly` reads 0 (or is missing) and `quota_5h` doesn't, the week is 5-hour × the
  agent's weekly/5-hour ratio from H200+ rows with both readings. Zeros are counted in the ratio because whole
  percents round both ways, and leaving them out would push it up. Today: claude 0.120 (n=180), codex 0.156 (n=77),
  gemini 0.248 (n=133). Estimated rows show "(N est.)", and the review and card say how they were estimated. A job
  reading 0 on both stays 0 (2 rows), because nothing says what it used.
- `job_metrics.refresh_rows` (`brief_fields`) re-reads a row's brief fields (departures, freecad, origins, finishes,
  partial) from the archive as it is now. Run on all H200+ rows, it changed one existing value: H633's origins,
  now [H215 brief], with departures 1. Every other change filled a gap: `finishes`/`partial` on 431 rows,
  `departures` on 108 rows that had None, `origins` None -> [] on 360 old backfilled rows.
- Parser: 97f25318 read only "Response (who): text". "Response: text" (H620, H632) and "Response (who)" after a
  `---` rule (H611, H616) were still missed, which is why those rows had `departures: None`. `_response_body` now
  takes the last line starting "Response" that begins a paragraph or follows `---`. A "Response: …" line inside the
  brief's own Request paragraph is still not the response (the existing P44 test).

H620–H629 review, re-run with the corrected rows (was -> now):
- Headline: "Sonnet $0.23 (n=6), Haiku $0.15 (n=3), Opus $0.46 (n=1)" -> "Sonnet $0.30 (n=4), Haiku $0.49 (n=3),
  Opus $0.46 (n=1)". Departures per job: "1 vs 2.2" -> "1 vs 2.8" (rows before H620 that had None now count).
- Random: "H625 (Haiku, tier 4-5): wk 0.00%, bugs 0 (tier rule avg: 3.41% / $5.64)" -> "H625 + H626 + H628 (Haiku,
  tier 4-5): wk 2.08% (2 est.), bugs 0, partial 2, total $0.96 (tier rule avg: 3.50% / $5.78)".
- Running: "Haiku on 4-5 (n=1): wk 0.00%, bugs 0, total $0.00" -> "Haiku on 4-5 (n=1): wk 2.08% (2 est.), bugs 0,
  partial 2, total $0.96".
- Last 10, tier 4-5: "Sonnet n=3 wk=0.67% … tot=$0.31; Haiku n=1 wk=0.00% … tot=$0.00" -> "Haiku n=1 wk=2.08% (2 est.)
  partial=2 tot=$0.96; Sonnet n=1 wk=1.00% tot=$0.46". Tier 0-1 Sonnet: "$0.00" -> "wk=0.24% (1 est.) $0.11".
- All H200+: Sonnet wk 0.54% -> 0.71% (75 est.) and tot $1.24 -> $1.34; Haiku $0.15 -> $0.49; Hydrogen
  $1.07 -> $1.08; Opus $5.95 -> $5.97. Others unchanged.
H625 still reads well below the tier's rule average, but it now pays for the two jobs that finished it, and it
says "partial 2".

Tests: tools/test_integrate.py (269/0; 11 new: bare "Response:" line, partial marks and prose that isn't one,
brief_fields, the chain's labels/model/tier/sums, a window with only the follow-on, both-zero, per-agent ratio,
missing weekly, the review line); tools/test_handoff.py (47/0; 9 new: Finishes read, each refusal, check on a tree).

Origin: H563 brief — its brief asked for "weekly quota per job" from `quota_weekly`, which H558 records as whole-percent deltas (0 for a small job), and it had no way to say a job finished another's work.
Origin: older — the bare "Response: text" lines that left H633's (and H620's, H632's, H611's) departures and origins empty go back to RESPONSE_HEADING (H105, before H200), which only knew headings.
Changed from the brief: `_response_body` widened past the H633 case (H620/H632/H611/H616 had the same miss), and refresh run on every H200+ row (fills gaps only, see above). `Finishes:` is also printed by `integrate.py review`.
Follow-up: docs/integrator.md (not in Touches) could say, where it describes writing an item's jobs, that the brief filing a job's leftovers carries `Finishes: H0NN`; review already prints the reminder.
Result: d2e92963; quick test passed (tools-only: integrate 269/0, handoff 47/0, all tool suites green); Finishes chain, partial mark and weekly estimate in the review; H633's row re-recorded (origin H215 brief); H620–H629 corrected above.
