### H482 — Measure: where a Codex job's tokens go, and how to start it on less

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small, claude

Kind: measure
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: William, 2026-12-11: "let's think about ways to make Codex's on-boarding more efficient or just use astra
for heavy jobs going forward" (Codex's large and medium routes now use gpt-6.2-astra, tools/hopper_settings.toml);
H263 section 5 (Claude workers spend a median 31% of a job's tokens before their first edit); C07.

Today: Codex jobs used 13–34% of Codex's 5-hour window each today (H449 19.4 M input tokens, 99% cached, 40 k
output, in 18 minutes), about 1.7% per million input tokens, against 1–5% for Claude jobs. Codex resends its whole
context at every step, so cost ≈ steps × context size.

Reading path: `.git/napkin-usage.jsonl` (`session_metrics`, `quota_deltas`, `session` per job) → the Codex rollout
files in `~/.codex/sessions/2026/12/11/` for H449, H453, H457, H458, H459 (match by session id) → what a Codex worker
is given at start (`02_Habits/REMEMBER_WHO_YOU_ARE.py --role worker`, `AGENTS.md`, the folder guides, `BOARD.md`).

Touches: docs/proposals/codex-onboarding.md (new), probes/H482-codex-onboarding/ (new)

Request:
1. For each of those jobs: number of steps, context size at each step (a small chart or table), tokens before the
   first edit, and the biggest single additions to context (which file or command output, how many tokens).
2. Split the cost: start-up brief and guides, reading code, test output, the job itself. Which part would a change we
   control shrink most (a shorter start-up for Codex, briefs that name line ranges, quieter test output, smaller
   reads)?
3. Write `docs/proposals/codex-onboarding.md`: the numbers, and the three changes worth making, each with its likely
   saving. Note anything that applies to Claude workers too.
4. If astra jobs have finished by the time you write it, compare their quota per million tokens with sol's.

No code changes (a probe script is fine).

Result line: the share of tokens spent before the first edit, and the top change with its estimated saving.

#### Response (claude-spruce-1211-163918, 2026-12-11)

Branch `claude/h482-codex-onboarding`. Wrote `docs/proposals/codex-onboarding.md` and `probes/H482-codex-onboarding/` (rollout reader, 41-job summary, quota fit; results kept).

Result: **7% of input tokens are spent before the first edit** (median of 41 Codex jobs, max 19%; Claude: 31%), so start-up is not the cost: reading is (38–62%, re-sent at every step). Top change: **compact Codex's context at ~100 k tokens** (`model_auto_compact_token_limit`), keeping 68% of input, estimated **15–25% saving** on jobs over 100 steps. Next: line-range briefs (~10–15%), fewer guardian reviews (~5%; they add a median 6.7% tokens). No astra job has finished: nothing to compare; `quota_fit.py` does it when one does (sol: 2.18% of the 5-hour window per M input).

Changed from the brief: also edited `probes/README.md` (table row for the new probe).
