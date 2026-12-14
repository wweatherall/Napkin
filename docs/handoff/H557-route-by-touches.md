### H557 — The hopper routes by Touches, not For: (T364, P109)

Author: Claude (integrator) | Date: 2026-12-13 | Status: open | For: medium

Item: T364
Completes: T364
Kind: tooling
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: P109, William, 2026-12-13: "Keep size in your briefs for historical reasons, but touches will now determine
routing." H549 and H554 (`docs/proposals/T358-token-burn-proxy.md`, `docs/proposals/T362-quota-burn.md`): files in
Touches plus H542's 0-5 rubric rank a job's quota burn at 0.73 on held-back jobs, `For:` at 0.46. The rubric is
`h542_rubric_score` in `probes/H549-token-burn-proxy/extract_features.py` (and H542's `is_app_code`).

Touches: tools/job.py (`route_for`, `may_take`, the board's job table), tools/test_integrate.py (not tools/hopper_settings.toml: the routes keep their names and values; William sets them)

Request:
1. A small function in `tools/job.py` (or a new `tools/difficulty.py` it imports) that scores a brief's Touches line
   with the same rubric, so the probe's number and the hopper's agree: +1 for 2-3 app-code files, +2 for 4+; +1 for
   crossing two of worker/viewport/tools; +1 for worker/ or the undo/save path; +1 for the geometry and tool files.
   Copy the rule (with its file patterns) rather than importing from `probes/`, and test it on five past briefs
   against `probes/H549-token-burn-proxy/job_dataset.csv`'s `h542_rubric`.
2. `route_for` and `may_take` pick the route by score: 0-1 `small`, 2-3 `medium`, 4-5 `large`. A brief with no
   app-code files in Touches (probes, investigations, docs) routes by its `For:`, because file counts miss those
   (H549 hand check). A brand (`For: large, claude`, P95) still binds as now.
3. The board's job table shows the score beside `For:` (e.g. `large · 4`), so William sees both.
4. Tests: the score on the five briefs; the route picked for a score of 1, 3 and 5 with `For:` saying otherwise; a
   no-code brief falling back to `For:`; a brand still binding.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`.

Response —

Resolution:
