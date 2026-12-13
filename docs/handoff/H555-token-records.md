### H555 — Token records count right: Codex's 50x overcount; tokens kept by kind (T363)

Author: Claude (integrator) | Date: 2026-12-13 | Status: answered | For: small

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
- **Codex single source:** Checked all 180 rollout files in `~/.codex/sessions` (from 2026-11-29 to 2026-12-13): 154 have token records and all 154 have both `event_msg/token_count` and `token_usage_record` (`0` have only one), with 0 single-source epoch resets. `tools/reading_cost.py` (`read_codex`) now reads `event_msg/token_count` (`info.total_token_usage`) alone, keeping real epoch restarts (`total < previous_total`) while ignoring `token_usage_record` so interleaved records cannot trigger false resets.
- **Per-kind breakdown:** Added `TOKEN_KINDS = ("fresh_input", "cache_write", "cache_read", "output")` to `Turn.token_kinds` and `measure()`'s `tokens_by_kind` across all three agents:
  - Claude: `input_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens`, `output_tokens`.
  - Gemini: `input_tokens`, `0` (`cache_write` not reported), `cache_read_tokens`, `output_tokens`.
  - Codex: `input_tokens - cached_input_tokens - cache_write_input_tokens` (since `input_tokens` includes cached/cache-write tokens and `total_tokens == input_tokens + output_tokens`), `cache_write_input_tokens`, `cached_input_tokens`, `output_tokens`.
- **Tests & snapshot:** Added `tools/test_reading_cost.py` (12/12 passing: interleaved Codex rollout, real Codex epoch restart, Claude streaming max-per-request, Gemini `PLANNER_RESPONSE`, and `sum(tokens_by_kind.values()) == tokens_total`). Regenerated `tests/reading_cost.json` (549 archived jobs; 0 kind-sum mismatches; 0 non-Codex total diffs; 62 Codex jobs updated).
- **Before / after Codex totals:**
  - `H522`: `448,114,256` -> `7,667,459` (`fresh_input: 312,074`, `cache_write: 0`, `cache_read: 7,319,552`, `output: 35,833`)
  - `H530`: `751,606,638` -> `11,468,651` (`fresh_input: 438,684`, `cache_write: 0`, `cache_read: 10,983,181`, `output: 46,786`)
  - `H491`: `565,897,756` -> `8,831,641` (`fresh_input: 243,385`, `cache_write: 0`, `cache_read: 8,559,872`, `output: 28,384`)

Result: `tools/TEST_YOUR_CODE_FAST.sh` passed (full scope triggered by `tests/reading_cost.json`: `READING COST TESTS: 12 passed, 0 failed`, all 49 feature suites passed, `QUICK 1363 passed, 0 failed in 58.4 s`).

Resolution:
