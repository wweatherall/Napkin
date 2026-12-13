# H549-token-burn-proxy

Measures per-job token burn (tokens in, out, cached-read, and API turns) across all merged jobs, fits pre-job complexity proxies per size class and per model with a newest-20% chronological holdout, and compares bug fixes against features at matched `Touches:` size; findings are in [docs/proposals/T358-token-burn-proxy.md](../../docs/proposals/T358-token-burn-proxy.md).

## Files

- `extract_tokens.py` — reads `docs/metrics/jobs.jsonl`, `.git/napkin-usage.jsonl`, `.git/napkin-job-attempts.jsonl`, `tests/reading_cost.json`, and local Claude/Codex/Gemini transcripts (read-only), sums all attempts/resumes per merged job, and writes `tokens_per_job.json`. Fixes two accounting traps: Claude's last-turn-only `napkin-usage.jsonl` entries (reads transcripts directly) and `reading_cost.py`'s Codex double-counting of interleaved `token_usage_record` + `token_count` streams (reads `event_msg/token_count` only).
- `extract_features.py` — reuses `probes/H542-job-quality/extract_jobs.py` (read-only import), `tools/dependency_map.py`, `tests/test_coverage.json`, folder guides, and `git cat-file --batch` at `<merge>^1` to compute leak-free pre-job proxies for every merged job. Writes `job_dataset.json` and `job_dataset.csv`.
- `analyze.py` — evaluates every candidate proxy and 2-/3-feature combination on `log10(tokens_total)` with an 80/20 chronological holdout (pooled with/without model, per `For:` size class, and per model), runs the matched-size bug-vs-feature comparison (tokens + H550 `pairs.csv` 14-day corrections), and writes `analysis_summary.json` and `worst_15_dossier.txt`.

## How to rerun

From the repository root (or any linked worktree):

```bash
python3 probes/H549-token-burn-proxy/extract_tokens.py    # ~5 s -> tokens_per_job.json
python3 probes/H549-token-burn-proxy/extract_features.py  # ~75 s -> job_dataset.json, job_dataset.csv
python3 probes/H549-token-burn-proxy/analyze.py           # ~2 s -> analysis_summary.json, worst_15_dossier.txt
```

Read-only with respect to `.git/`, `docs/metrics/`, `probes/H542-job-quality/`, and local transcript directories. Uses Python standard library only.
