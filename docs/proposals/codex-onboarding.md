# Where a Codex job's tokens go, and how to start it on less (H482)

Author: claude-spruce-1211-163918 | 2026-12-11 | Probe: `probes/H482-codex-onboarding/` | For: William, integrator

**Answer.** Start-up is not what costs. Across 41 Codex jobs the median share of a job's input tokens spent before
the first edit is **7%** (max 19%; Claude workers: 31%, H263 §5). The cost is the reading that follows: Codex
re-sends its whole context at every step, so each file it reads is paid for again at every later step. Top change:
**have Codex compact its context at about 100 k tokens** (`model_auto_compact_token_limit` in `~/.codex/config.toml`),
which keeps 68% of input tokens, an estimated **15–25% saving** per heavy job after the cost of compacting.

## The numbers

One step is one model response. Cost of a step ≈ its context size, and Codex bills about **2.2% of the 5-hour window
per million input tokens** (62 sol jobs today: 1295% of windows over 594 M input, 99% of it cached; `quota_fit.py`).
Quota deltas are shared with concurrent jobs, so per-job figures are noisy; the sum is steady.

| Job | Steps | Context first → last | Input sum | First edit at step | Input before it |
|---|---|---|---|---|---|
| H449 | 141 | 20.8 k → 197 k | 20.8 M | 14 | 4% |
| H453 | 77 | 21.0 k → 171 k | 10.0 M | 11 | 6% |
| H457 | 107 | 21.1 k → 171 k | 14.3 M | 11 | 5% |
| H458 | 111 | 21.2 k → 160 k | 14.0 M | 30 | 18% |
| H459 | 85 | 21.1 k → 135 k | 9.4 M | 12 | 7% |
| all 41 on disk | median 79 | 25 k → median ~150 k | median 8.9 M | median 11 | median 7% |

Context grows about 1.3–1.5 k tokens a step, almost linearly: no step adds much, the job is long. Per-job lines are in
`results-2026-12-11.txt`; the five above in detail in `five-jobs-2026-12-11.txt`.

**Biggest single additions** (all hit Codex's cap of about 11 k tokens per output, so the model is reading whole
files or wide `sed` ranges in one call): H449's `BOARD.md`+`viewport/tools/CLAUDE.md`+`docs/testing.md` read (11 k),
`cat viewport/tools/{rect,circle,polygon}_tool.gd` (H453, 11 k), `cat viewport/history.gd viewport/worker_client.gd …`
(H458, 11 k), `sed` of `viewport/main.gd` plus `presenter.gd` (H457, 11 k), `cat viewport/…` (H459, 11 k). A test run's
output reaches 7–11 k tokens in H453, H458 and H459.

## Split of cost (what each kind of output costs once re-sent at every later step)

| | H449 | H453 | H457 | H458 | H459 |
|---|---|---|---|---|---|
| Reading code and docs | 62% | 38% | 46% | 41% | 38% |
| Start-up (system prompt, tools, AGENTS.md, brief) | 14% | 16% | 16% | 17% | 19% |
| The model's own text, reasoning, commands | 15% | 18% | 17% | 15% | 13% |
| Test output | 4% | 21% | 7% | 19% | 18% |
| Start-of-job guides (BOARD.md, handoff, job.py) | 1% | 6% | 11% | 6% | 5% |
| Edits and other | 3% | 1% | 3% | 2% | 6% |

The start-up 21 k tokens is mostly not ours: Codex's system prompt (~6 k), its tool list (~8 k: `exec` alone is ~4 k,
the unused `mcp__cua_repl` and `collaboration` tools ~2.5 k) and the developer notes (~2 k); sizes by character count.
What we write is AGENTS.md (6.8 k characters, ~1.9 k tokens) and the start-up brief (12.9 k characters, ~3.6 k tokens):
**~5.5 k tokens, about 4% of a job's cost.** Halving it saves 2%.

Also: each job runs a second, hidden "guardian" session (`codex-auto-review`) that judges every escalated command:
median 12 escalations a job, 10–13 extra model calls, adding a median **6.7%** (up to 12%) to the job's input
tokens. It is a separate (small) model, so its quota cost is probably lower than its token share.

## Three changes worth making

1. **Compact at ~100 k tokens.** Today Codex's window is 475 k and nothing compacts (`~/.codex/config.toml` has no
   limit set); jobs end at 135–295 k. Capping the context at 100 k keeps 68% of total input over the 41 jobs
   (80 k: 56%; 120 k: 78%); the long jobs gain most (H308 and H318: 48–51% kept). Each compaction costs about one
   step at 100 k plus a summary, say +2%, and may make the model re-read a file it forgot, so I estimate **15–25%
   saving on jobs over 100 steps, ~10% on short ones**. This is a trial, not a promise: run it on three jobs and
   compare quota per job against `quota_fit.py`'s 20.9% average.
2. **Briefs that say what to read, and a smaller `Reading path`.** Reading is 38–62% of cost and the biggest reads
   are whole-file `cat`s at the 11 k cap. A brief that names `file:lines` for the code it touches (and "do not read
   X") should cut read volume by a third: **~10–15% saving**. The integrator already writes Reading paths; the
   change is line ranges rather than file names, and a worker habit "`sed -n` ranges, `rg` first, no `cat` of a file
   over 300 lines" in AGENTS.md (the cost of that line: ~30 tokens).
3. **Fewer guardian reviews.** Allow the commands every job runs without review (`python3 tools/…`, `git` in the
   job's own worktree, `rg`, `sed -n`, `tools/TEST_*.sh`) as execpolicy rules in `~/.codex/rules/`, so escalations
   fall from 12 to a few: **~5% saving** and less waiting for the reviewer. The same file can drop the unused plugin
   tools (cua_repl, collaboration) for ~3 k tokens off every step, about **2%**.

Not worth doing first: shortening the start-up brief or AGENTS.md (2%), or dropping `model_reasoning_effort` from
"high" (output is only ~0.3% of tokens; it may change step count, which I did not measure).

## Astra versus sol

No astra job has finished yet: every rollout on disk today is `gpt-6.2-sol` (plus the guardian). H479, the first job
after the settings change, still ran on sol. When one finishes, `python3 probes/H482-codex-onboarding/quota_fit.py`
prints quota per million input tokens and per job for each model apart. Sol's figure to beat: 2.18% per M input,
20.9% per job.

## Applies to Claude workers too

- Compaction: Claude Code compacts on its own near the window's end; a lower threshold there is the same trade.
  Claude's cached input is billed far lower, so the gain is smaller than for Codex.
- Line-range briefs and no whole-file `cat` apply unchanged; test output belongs in a summary (`job.py run` is meant
  to keep it quiet, yet test output was 18–21% of cost in H453, H458 and H459, so check those jobs used it).
- Claude's 31% before-first-edit is a real start-up cost (H263 §5); Codex's 7% is not. Fixing Claude's start is a
  separate question from fixing Codex's cost.

## Limits of these numbers

Token sizes are estimated from characters (3.6 a token), not counted. "Kind" is a regex on the command, so batched
calls are filed under their dominant kind. The cap figure assumes quota follows input tokens; the fit of quota to
uncached vs cached tokens was not possible here (numpy missing), and cached tokens are 98% of all input. Quota per
job includes other sessions' use of the same window.
