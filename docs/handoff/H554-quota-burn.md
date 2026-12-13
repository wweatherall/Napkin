### H554 — Probe: each job's burn as a percent of quota, and what predicts it (T362)

Author: Claude (integrator) | Date: 2026-12-13 | Status: open | For: large

Item: T362
Completes: T362
Kind: investigation
Brief effort: files_read=4 questions=0 revisions=0 full=false

References: William, 2026-12-13: "Is it possible to get % burns in for tokens and see what the data gives?" H549
(`probes/H549-token-burn-proxy/`, `docs/proposals/T358-token-burn-proxy.md`) measured burn as raw tokens, adding
fresh input, cache writes, cache reads and output alike; cache reads are most of it (H546: 1.92M of 2.0M) and cost a
fraction, so its per-model multipliers (Sol 2.54x Hydrogen) may not be quota. H542 used quota percent directly, but
almost every job shares its account with another session (`.git/napkin-usage.jsonl` `concurrency`: Claude jobs with
the integrator, who is Opus on the same account; Codex and Gemini with other workers), so a job's delta isn't its own.

Data (all read-only):
- Quota histories, one row a minute or so, from about 2026-12-04: `/Users/Will/Sites/claude-usage/history.jsonl`
  (`claude-5h`, `claude-7d`, fraction left, 1% steps, `resets`), `/Users/Will/Sites/codex-usage/history.jsonl`
  (`codex-5h`, `codex-weekly`, 1% steps), `/Users/Will/Sites/agy-usage-monitor/history.jsonl` (`gemini-5h`,
  `gemini-weekly`, fine-grained). A reset shows as a jump up: split windows there.
- Per-turn tokens with timestamps from the sessions' transcripts (H549's `extract_tokens.py` already reads all three
  agents'; reuse it, keeping fresh in, cache write, cache read and output apart). Include sessions that aren't jobs:
  the integrator's own (Claude, this account), the hopper watcher's, and any other session in the transcripts dirs
  in the window, or the fit will charge their draw to the jobs.
- Job windows and models: `.git/napkin-usage.jsonl`, `.git/napkin-job-attempts.jsonl`.

Touches: docs/proposals/T362-quota-burn.md (not probes/H549-token-burn-proxy/analyze.py: read and reuse; new files go in a new folder named for this job under probes/)

Request:
1. **Exchange rates.** Per provider (and per model within it where the data separates them: Opus vs Sonnet, Hydrogen
   vs Neon, Sol vs Astra), fit how much 5-hour and weekly quota one million tokens of each kind draws, from the quota
   drops over time windows against every session's tokens in those windows (non-negative least squares or similar;
   say what you used and why). Report the weights with an uncertainty, and how well they explain the drops on held-back
   days. If cache reads come out near zero or a provider's 1% steps are too coarse to fit some weight, say so.
2. **Per-job burn.** Apply the weights to each job's own tokens: percent of 5-hour and of weekly quota, per job, for
   every job inside the history's dates (the rest can't be checked; list them apart). Check it against H542's raw
   deltas on the few `solo` jobs.
3. **Per model, same brief:** the multipliers H549 gave in raw tokens, redone in weekly-quota percent, and in percent of
   each provider's weekly allowance per 100 useful app lines. Say whether the ranking changes.
4. **Proxy:** rerun H549's proxy search (its features, its chronological holdout, per `For:` size) with weekly-quota
   percent per job as the target. Say whether `log1p(touches_total_files) + rubric` still ranks best, and give the
   formula in percent so the integrator can read a brief and say "about N% of Gemini's week".
5. **One line per provider** William can use: "a typical small / medium / large job costs about N% of the week".
6. Write `docs/proposals/T362-quota-burn.md` (replace the draft) and a `jobs_quota.csv`. No change to
   `tools/hopper_settings.toml`.

Read-only on `.git/`, `docs/metrics/`, the monitors' folders and the transcripts.

Checks: the probe reruns from its README; `tools/TEST_YOUR_CODE_FAST.sh`.

Response —

Resolution:
