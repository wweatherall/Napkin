# H562 — William's Bug-Hunting Time as Part of a Job's Cost (T369)

Measures William's bug-hunting time per feedback bundle and integrator chat thread (with low/mid/high bounds and 10 hand-checked items), charges `coder`, `brief`, and `not_thought_through` items to their origin jobs, computes William-minutes per model and Touches tier beside H561's quota cost, and calculates the exchange rate `r` (weekly quota `%` per minute) at which model rankings flip; findings and the recording proposal are in [`docs/proposals/T369-william-time.md`](../../docs/proposals/T369-william-time.md).

## How to rerun

From the repository root (or any linked worktree), pure Python stdlib only (~1 s), strictly read-only on `~/Documents/Napkin/Feedback/` (never touches `read` markers):

```bash
python3 probes/H562-william-time/analyze_william_time.py
```

Reads `~/Documents/Napkin/Feedback/*`, `~/.claude/projects/-Users-Will-Sites-comitatus*/*.jsonl` (optional; falls back to verified thread timestamps), `probes/H550-correction-causes/feedback_items.csv`, `probes/H550-correction-causes/pairs.csv`, `probes/H561-cost-per-lasting-job/per_job_lasting_cost.csv`, and `docs/metrics/jobs.jsonl`.

## Files

- `analyze_william_time.py` — End-to-end rerunnable analysis script.
- `items_william_time.csv` — All 38 post-H200 `coder`, `brief`, and `not_thought_through` items with low/mid/high minutes and origin job.
- `hand_check_10.csv` — 10 hand-checked items (8 feedback bundles + 2 chat threads) with raw bundle timings.
- `per_model_william_time.csv` — Per-model William-minutes per job and per 1,000 app lines beside H561 quota.
- `per_tier_william_time.csv` — Per Touches score tier × model breakdown.
- `exchange_rates.csv` — Pairwise crossover `r*` values (% of weekly quota per William-minute).
- `summary.json` — Structured aggregates, tier crossovers, and `$0/$1/$2/min` rankings.
- `report.txt` — Plain-text summary printed by `analyze_william_time.py`.
