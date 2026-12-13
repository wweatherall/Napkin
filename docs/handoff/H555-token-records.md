### H555 — Token records count right: Codex's 50x overcount; tokens kept by kind (T363)

Author: Claude (integrator) | Date: 2026-12-13 | Status: open | For: small

Item: T363
Completes: T363
Kind: bug
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: H549 (`docs/proposals/T358-token-burn-proxy.md` section 1) found two counting bugs. (1)
`tools/reading_cost.py` reads Codex rollouts' `token_usage_record` (the thread's total) and `event_msg/token_count`
(the turn's) into one running `previous`; when a turn total follows a thread total, `total < previous` looks like a
new counter epoch and re-adds the whole total, about 50x over (H522: 448M counted, 8.2M real). (2) Claude's line in
`.git/napkin-usage.jsonl` holds only the last turn's context and output (H546: 104,740 in, real session 2.0M), but
that comes from `comitatus/09_Tools/MEASURE_TOKEN_USE.py`, outside this repo: not this job (a To-do for the integrator).

Touches: tools/reading_cost.py, tests/reading_cost.json (and a new test file beside it)

Request:
1. `reading_cost.py`: count Codex tokens from one source per rollout (H549 used `event_msg/token_count` alone; check
   which is complete on old and new rollouts and say), so a mix can't fake an epoch. Keep real epochs (a resumed or
   compacted rollout restarting its count).
2. Keep the kinds apart where the agent reports them: fresh input, cache write, cache read, output, for all three
   agents, in what `reading_cost.py` returns and writes to `tests/reading_cost.json`; totals stay as now.
3. A new `tools/test_reading_cost.py`: a rollout fixture interleaving both record kinds counts once; a real epoch restart still counts; kinds sum
   to the total. Regenerate `tests/reading_cost.json` and give H522's and two other Codex jobs' totals before and after.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`.

Response —

Resolution:
