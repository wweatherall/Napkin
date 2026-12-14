### H560 — The hopper routes a tenth of jobs to a random model from a wide pool, and says so (T367)

Author: opus-integrator | Date: 2026-12-13 | Status: answered | For: small

Item: T367
Completes: T367
Kind: tooling
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: William, 2026-12-13, passing on ChatGPT: "Implement 10% randomized routing. Randomize among eligible
models within comparable difficulty tiers, and record those assignments." H557 routes by the Touches score
(`route_size`, `route_for` in `tools/job.py`). Without some random assignment, every per-model comparison is
confounded by our own routing (H542, H553 both say so). William, 2026-12-13, on the pool: "let's do it anywhere
between like Haiku and Opus, and hydrogen and neon, and whatever the lowest grade OpenAI model is, and Sol. Like
anything within those range can get it." So not within the tier: any job, any of these models.

Touches: tools/job.py (`route_for`, the launch record), tools/hopper_settings.py (the new setting and its check),
tools/hopper_settings.toml, tools/test_integrate.py, tools/test_integrator.py (if the settings check is tested there)

Request:
1. Settings in `hopper_settings.toml`, under a new `[random_routing]`: `share = 0.10` (checked 0 to 1 by
   `hopper_settings.py`) and `pool`, William's range: `["claude:haiku", "claude:sonnet", "claude:opus",
   "gemini:gemini-4-hydrogen-medium", "gemini:gemini-4-neon-medium", "codex:gpt-6.1-terra", "codex:gpt-6-luna",
   "codex:gpt-6.2-sol"]` (William, 2026-12-13: "you can include Luna as well from open ai"; `gpt-6-luna` is the newest
   Luna in `~/.codex/models_cache.json`).
   Terra is the lowest OpenAI model we know of (`[models]` comment); if launching it or Luna fails, say so in your response
   and leave it in the pool for William to decide. Astra stays out (above Sol).
2. With probability `share`, `route_for` picks uniformly from `pool`, whatever the job's Touches tier, skipping
   agents below their quota floor (if all are low, fall back to the normal route). Never for a job bound to a brand
   (P95) or sent to a named agent (`SEND_A_JOB.py`). Use a seeded `random.Random` you can pass in tests.
   `may_take` lets a pool agent take a job only when the hopper launched it there (a free agent asking for work
   still follows the routes).
3. The launch records `routed: random` or `rule` where the job's usage/attempt record keeps its agent and model, so
   T365's `merge_row` field can read it, and the board's live label shows "(random)" for such a job.
4. Tests: share 0 never randomises; share 1 picks only pool entries, can pick one outside the job's tier, and skips
   a low agent; a brand job is never randomised; the record says which.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`; `python3 tools/hopper_settings.py`.

Result line: where the share and pool live and how a random launch is recorded.

Response:
Added `[random_routing]` (`share = 0.10`, 8-model `pool`) to `tools/hopper_settings.toml` with validation in `tools/hopper_settings.py`, implemented random routing in `tools/job.py` (`_pick_route`, `route_for`, `_next_hopper_candidate`, `takeable`, `hopper_step`, `take`, `record_attempt`, `live_label`), and updated `tools/job_metrics.py` (`attempt_stats` / `merge_row`) so `merge_row` reads `routed` instead of hardcoding `"rule"`. Added tests in `tools/test_integrate.py` (`INTEGRATE TESTS: 190 passed, 0 failed`), ran `python3 tools/hopper_settings.py` (clean), and ran `tools/TEST_YOUR_CODE_FAST.sh` (all 16 tools suites passed).

Changed from the brief:
- `tools/job_metrics.py`: updated `attempt_stats` and `merge_row` to read `routed` from the attempt record / queue state instead of hardcoding `"rule"` (P73 mechanical consequence of requirement 3).

Result: `share` (0.10) and `pool` (8 models) live under `[random_routing]` in `tools/hopper_settings.toml` (checked by `tools/hopper_settings.py`); a random launch records `routed: "random"` on `st["launched"][jid]`, `st["jobs"][jid]` (and `"(random)"` in `live_label`), and `napkin-job-attempts.jsonl` via `record_attempt`, which `job_metrics.merge_row` reads.
