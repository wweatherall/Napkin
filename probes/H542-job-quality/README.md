# H542-job-quality

Measures per-job code survival (14-day git blame), `(a)/(b)/(c)/(d)` correction attribution, landmines, future refactors, partial work, complexity predictors, and model routing quality across all 338 merged jobs since H200; findings are in [docs/proposals/job-quality-probe.md](../../docs/proposals/job-quality-probe.md).

## Files

- `extract_jobs.py` — joins `docs/metrics/jobs.jsonl`, `.git/napkin-usage.jsonl`, `.git/napkin-job-attempts.jsonl`, `docs/handoff-archive.md`, `docs/handoff/`, `docs/follow-ups.md`, and `git blame --first-parent` 14-day survival across `worker/`, `viewport/`, and `tools/` app code (excluding tests and `worker/scenario/`). Writes `raw_jobs.json` and `correction_pairs.json`.
- `classify_corrections.py` — classifies every 14-day modification pair and future refactor into `(a)` coder error, `(b)` brief gap, `(c)` William design/feel decision, or `(d)` normal follow-on work with one-line evidence, using briefs, responses, rulings, and William's feedback index (`tools/READ_WILLIAMS_FEEDBACK.py --no-mark`). Writes `classified_pairs.json` and `jobs_enriched.json`.
- `analyze.py` — computes the leak-free pre-job complexity rubric (`0–5`), evaluates candidate complexity predictors (AUC and Spearman rho), runs confounder-controlled model comparisons (including Opus-coded vs Codex-coded under an Opus integrator), and exports `per_job_quality.csv` and `analysis_summary.json`.
- `per_job_quality.csv` — the per-job quality table (338 rows, one per merged job from H200 to H540).
- `hand_check_30.csv` — 30-job full manual verification (5 Opus, 5 Sonnet, 6 Sol, 2 Astra, 6 Hydrogen, 6 Neon; 24/30 = 80.0% exact agreement).

## How to rerun

From the repository root (or any linked worktree):

```bash
python3 probes/H542-job-quality/extract_jobs.py
python3 probes/H542-job-quality/classify_corrections.py
python3 probes/H542-job-quality/analyze.py
```

Total runtime: ~30–55 seconds (dominated by `git blame --first-parent` over the 418 code-touching first-parent commits since H200). Read-only with respect to `.git/`, `docs/metrics/`, and William's feedback bundles (`--no-mark`).
