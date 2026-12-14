# H561 — Cost per Lasting Job & Coder × Integrator Matrix (T368)

Measures each H200+ job's own quota plus the quota of every later job that corrected it with cause `coder` or `brief` (from H550/H552, splitting multi-target repairs by lines), compares plain vs. lasting cost per model and per Touches score tier, and builds the coder × integrator matrices (brief writer and merger separately); findings are in [`docs/proposals/T368-cost-per-lasting-job.md`](../../docs/proposals/T368-cost-per-lasting-job.md).

## How to rerun

From the repository root (or any linked worktree), pure Python stdlib only (~1 s):

```bash
python3 probes/H561-cost-per-lasting-job/analyze_lasting_cost.py
```

Reads `docs/metrics/jobs.jsonl`, `probes/H554-quota-burn/jobs_quota.csv`, `probes/H542-job-quality/per_job_quality.csv`, `probes/H550-correction-causes/pairs.csv`, and git commit trailers (plus `~/.gemini/antigravity-cli/brain/d5b7c300-0a97-4109-8d60-7d31d572461b/` if present locally to verify `integrator-gemini-1209-2130`'s model).

## Files

- `analyze_lasting_cost.py` — End-to-end rerunnable analysis script.
- `per_job_lasting_cost.csv` — Per-job table for all 358 merged jobs since H200 (`H200`–`H560`), with own quota, split `coder`/`brief` correction quota, lasting cost, and raw + recovered brief/merge integrator models.
- `summary.json` — Structured aggregates (by model, sensitivity checks, Touches score tiers, and coder × integrator matrices).
- `report.txt` — Plain-text summary printed by `analyze_lasting_cost.py`.
