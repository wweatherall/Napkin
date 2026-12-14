### H557 — The hopper routes by Touches, not For: (T364, P109)

Author: Claude (integrator) | Date: 2026-12-13 | Status: answered | For: medium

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

Response — Gemini (gemini-elm-1213-183843), 2026-12-13:
Branch `gemini/h557-route-by-touches`, commit `61a181b7`.

Implemented Touches-based routing in `tools/job.py`:
- Added `_is_app_code`, `touches_score`, and `route_size` copying H542/H549's 0-5 rubric (`+1` for 2-3 app-code files, `+2` for 4+, `+1` for crossing 2+ of `worker/`/`viewport/`/`tools/`, `+1` for `worker/` or undo/save paths, `+1` for geometry/tool paths), mapping 0-1 -> `small`, 2-3 -> `medium`, 4-5 -> `large`, and falling back to `For:` when `n_code == 0`.
- Updated `route_for` and `may_take` to route by `route_size(job)` while keeping `brand` binding.
- Updated `table` to show `<for> · <score>` (e.g. `large · 3`, `medium, Claude · 0`).
- Added H557 tests in `tools/test_integrate.py` verifying `touches_score` on five past briefs (H450=1, H462=2, H464=3, H453=4, H510=5) against `probes/H549-token-burn-proxy/job_dataset.csv`, routing for scores 1/3/5 overriding `For:`, no-code fallback to `For:`, brand binding, and `table()` output; updated the two existing `BOARD.md` table assertions in `tools/test_integrate.py` for the new `· <score>` format.

Verified with `python3 tools/job.py test` (tools-scope quick test on `61a181b`: all 16 tools feature suites passed in 45 s, including `INTEGRATE TESTS: 175 passed, 0 failed`).

Result: 61a181b; tools quick test 16/16 suites (INTEGRATE TESTS 175/175); hopper routes by Touches rubric score and board table shows For: · score.

Resolution:
