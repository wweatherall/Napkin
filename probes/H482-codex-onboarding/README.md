# H482: where a Codex worker's tokens go (findings: docs/proposals/codex-onboarding.md)

Reads Codex rollouts (`~/.codex/sessions/*/*/*/rollout-*<session>.jsonl`, found through the `take` rows of
`<repo>/.git/napkin-usage.jsonl`) and prints steps, context per step, first-edit share, what each kind of tool output
costs once re-sent, and what a context cap would keep. Read-only; no fixture.

- `python3 codex_tokens.py H449 H453 ...`: one job in detail (cost share by what was added; five biggest outputs).
- `python3 summary.py`: every rollout on disk with 30+ steps; one line per job, then medians.
- `python3 quota_fit.py`: quota (codex-5h) per million input tokens, by model (astra and sol apart, once astra jobs finish).
- Results kept: `results-2026-12-11.txt`, `five-jobs-2026-12-11.txt`.

Method notes: a "step" is one model response (`token_usage_record`); its `input_tokens` is the context sent. A tool
output added at step s is re-sent at every later step, so its cost is tokens × (steps after s). Output size is
estimated at 3.6 characters a token from what the model saw (Codex cuts a single output at about 11 k tokens). An edit
is any call writing a repo file (python `write_text`, `apply_patch`, `cat >` outside /tmp, `sed -i`, git add/commit).
Kinds are by regex on the command, so "mixed" means a call that read both guide files and code.
Quota deltas are shared with concurrent jobs, so per-job quota is noisy; the sum over 62 jobs is not.
