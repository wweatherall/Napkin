### H560 — The hopper routes a tenth of jobs at random within their tier, and says so (T367)

Author: opus-integrator | Date: 2026-12-13 | Status: open | For: small

Item: T367
Completes: T367
Kind: tooling
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: William, 2026-12-13, passing on ChatGPT: "Implement 10% randomized routing. Randomize among eligible
models within comparable difficulty tiers, and record those assignments." H557 routes by the Touches score
(`route_size`, `route_for` in `tools/job.py`). Without some random assignment, every per-model comparison is
confounded by our own routing (H542, H553 both say so).

Touches: tools/job.py (`route_for`, the launch record), tools/hopper_settings.py (the new setting and its check),
tools/hopper_settings.toml, tools/test_integrate.py, tools/test_integrator.py (if the settings check is tested there)

Request:
1. A setting `random_share` in `hopper_settings.toml` (`[routing]` or beside `[routes]`), 0.10, checked to be
   between 0 and 1 by `hopper_settings.py`.
2. With that probability, `route_for` picks uniformly among the entries of the job's own route (its Touches tier)
   that aren't below their quota floor, instead of the first. Never for a job bound to a brand (P95), never for a
   job sent to a named agent (`SEND_A_JOB.py`), never outside the tier. Use a seeded `random.Random` you can pass
   in tests.
3. The launch records `routed: random` or `rule` where the job's usage/attempt record keeps its agent, so T365's
   `merge_row` field can read it, and the board's live label shows "(random)" for such a job.
4. Tests: share 0 never randomises; share 1 picks among eligible entries only and skips a low one; a brand job is
   never randomised; the record says which.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`; `python3 tools/hopper_settings.py`.

Result line: where `random_share` lives and how a random launch is recorded.
