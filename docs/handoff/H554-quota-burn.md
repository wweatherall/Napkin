### H554 — Probe: each job's burn as a percent of quota, and what predicts it (T362)

Author: Claude (integrator) | Date: 2026-12-13 | Status: answered | For: large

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

Response — Built pure-Python rerunnable probe in `probes/H554-quota-burn/` (`extract_turns.py`, `fit_rates.py`, `analyze_quota.py`, `README.md`, `exchange_rates.json`, `jobs_quota.csv`, `quota_summary.json`) and replaced the draft in `docs/proposals/T362-quota-burn.md`. No change to `tools/hopper_settings.toml` or `probes/H549-token-burn-proxy/`.

1. **Exchange rates (Lawson-Hanson NNLS + 6h block bootstrap, running-min envelope per reset epoch):**
   - Unaccounted idle-window drops are 0.0% (Claude), 0.0% (Codex), and 0.4% (Gemini) once all local sessions (including Opus integrator, `codex-auto-review`, `archived_sessions`, and subagents) are counted.
   - Per-model separation is essential on all three providers and holds strongly on held-back days: `claude-5h` test `R² = +0.945` (`MAE = 0.61%`, `0.989x`), `claude-7d` (4h windows) test `R² = +0.991` (`MAE = 0.20%`, `1.014x`), `gemini-5h` test `R² = +0.958` (`MAE = 0.44%`, `0.963x`), `codex-5h` (Dec 13 holdout) test `R² = +0.926`, `codex-weekly` test `R² = +0.769` (`1.058x`). Cache reads are non-zero on all providers (~1/30–1/60 of uncached input per token, ~40–60% of total burn). `claude-5h / claude-7d = 7.58x` (`R² = 0.972`) and `gemini-5h / gemini-weekly = 4.00x` (`R² = 0.919`).
2. **Per-job burn & solo validation (`jobs_quota.csv`, 510 merged jobs):**
   - 241 jobs inside monitor history dates (240 usable); 269 outside (207 usable, flagged `in_history_window = False`). 14 multi-provider jobs (e.g. `H530`: 22.2% Codex Astra + 0.27% Gemini Hydrogen; `H531`: 14.7% Codex Astra + 0.30% Gemini Hydrogen) have per-provider shares split out and are excluded from single-model regressions.
   - On 55 true same-provider solo jobs inside history: Gemini 5h `R² = 0.995` (`MAE = 0.32%`, `n=35`; H542 weekly `R² = 0.925`), Claude 5h `R² = 0.968` (`MAE = 0.47%`, `n=18`), Codex solo (`H544` Astra) `16.35%` vs `17.0%` weekly (`104.5%` vs `111.0%` 5h).
3. **Per-model multipliers (same brief) & per 100 useful app lines — ranking flips:**
   - Weekly quota `%` vs Hydrogen (all single-provider usable): **Sonnet 0.81x (#1)**, **Hydrogen 1.00x (#2)**, **Opus 1.45x (#3)**, **Neon 3.19x (#4)**, **Sol 3.75x (#5)**, **Astra ~14x (#6, n=4)**.
   - Weekly `%` per 100 useful (14d surviving) app lines: **Hydrogen 0.49%**, **Sonnet 0.51%**, **Opus 0.76%**, **Sol 1.40%**, **Neon 1.45%**, **Astra 13.8%** (`n=2`).
4. **Proxy in weekly-quota `%`:** `log1p(touches_total_files) + h542_rubric` (+ model) still ranks best on the newest-20% chronological holdout (`R² = +0.515`, `rho = +0.722`, median error `1.41x`, beating `brief_words + rubric` `R² = +0.468`, `rho = +0.639`). Scriptable formula for `%` of provider's week is in `docs/proposals/T362-quota-burn.md` §4.
5. **One line per provider (typical `small` / `medium` / `large`, single-provider medians):**
   - **Claude:** `0.34% / 0.65% / 1.64%` of week *(worker jobs only; ~41% of Claude's week is non-job / Opus integrator)*.
   - **Gemini:** `0.39% / 0.98% / 3.45%` of week.
   - **Codex:** `1.18% / 2.44% / 4.23%` of week on Sol *(or `~14–22%` per large Astra job)*.

Result: `probes/H554-quota-burn/` end-to-end rerun from README passed (~15 s); `tools/TEST_YOUR_CODE_FAST.sh` passed (536 passed, 0 failed, tools-only scope).

Resolution:
