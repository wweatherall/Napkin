# T362: Quota-Percent Burn per Job & Proxy Analysis

**References:** William (2026-12-13): *"Is it possible to get % burns in for tokens and see what the data gives?"* Follows up H549 ([T358-token-burn-proxy.md](T358-token-burn-proxy.md)) and H542 ([job-quality-probe.md](job-quality-probe.md)).
**Probe:** [`probes/H554-quota-burn/`](../../probes/H554-quota-burn/README.md) (pure Python stdlib, rerunnable end-to-end in ~15 s) and [`jobs_quota.csv`](../../probes/H554-quota-burn/jobs_quota.csv).

## Short Answer

1. **One line per provider (typical `small` / `medium` / `large` job as `%` of that provider's weekly quota, single-provider medians):**
   - **Claude** (`sonnet` small/med, `opus` large): a typical `small` / `medium` / `large` job costs about **0.34% / 0.65% / 1.65%** of Claude's week *(plus ~41% of Claude's weekly burn goes to non-job sessions, mostly the Opus integrator)*.
   - **Gemini** (`hydrogen` small/med, `neon` large): a typical `small` / `medium` / `large` job costs about **0.40% / 1.0% / 3.5%** of Gemini's week.
   - **Codex** (`sol` small/med/large; `astra` on 4 recent jobs): a typical `small` / `medium` / `large` job costs about **1.2% / 2.4% / 4.2%** of Codex's week on Sol *(or **~14–22%** of Codex's entire week for a single `large` Astra job!)*.
2. **Does the per-model ranking change from H549's raw tokens?** **Yes — dramatically.** On the same brief (`log1p(touches_total_files) + h542_rubric`), **Sonnet** becomes the cheapest model (**0.79x** Hydrogen, vs 1.45x in raw tokens), **Opus** (**1.42x**) is cheaper as a share of its week than both **Neon** (**3.17x**) and **Sol** (**3.68x**), and **Astra** (**~14x**, 4 jobs) is by far the most expensive. Per **100 useful app lines** (14-day surviving lines from H542), **Hydrogen (0.49%)** and **Sonnet (0.51%)** tie for #1, followed by **Opus (0.76%)**, **Sol (1.40%)**, **Neon (1.45%)**, and **Astra (13.8%, n=2)**.
3. **Do the fitted exchange rates actually match reality?** **Yes.** On **55 true same-provider solo jobs** inside the monitor histories (where >99% of that provider's tokens belonged to the one job), predicted 5h burn matches raw monitor deltas with **`R² = 0.995` on Gemini (`MAE = 0.34%`, `n = 35`)** and **`R² = 0.968` on Claude (`MAE = 0.47%`, `n = 18`)**, and on the sole pure-solo Codex job (`H544` Astra) predicts `16.35%` vs `17.0%` weekly (`104.5%` vs `111.0%` 5h).
4. **Does H549's pre-job proxy still rank best in weekly-quota `%`?** **Yes — and it gets stronger.** `log1p(touches_total_files) + h542_rubric` (+ model) holds cleanly on the newest-20% chronological holdout with **`R² = +0.518`**, **`Spearman rho = +0.729`**, and **median error `1.41x`** (up from `R² = +0.353`, `1.64x` in raw tokens), again beating `brief_words + rubric` (`holdout R² = +0.470`, `rho = +0.645`). No change to `tools/hopper_settings.toml`.

---

## 1. Exchange Rates (% Quota per 1M Tokens)

### Data cleaning & method
- **All local sessions included:** We scanned every Claude (`159` sessions, `9,594` turns), Codex (`101` sessions including `archived_sessions` and `codex-auto-review`, `4,335` turns), and Gemini (`89` sessions, `4,832` turns) transcript active from `2026-12-04 19:00 UTC` onward. Unaccounted ("idle-window") quota drops were **0.0%** on Claude, **0.0%** on Codex, and **0.4%** on Gemini — virtually 100% of quota burn is explained by local transcripts.
- **Monitor cleaning:** Raw `history.jsonl` files have stale-cache echoes (idle Claude sessions re-emitting old headers, and ~0.5% stale-replica jitter in `agy-usage-monitor`). Splitting at real resets (`resets` timestamp advances >10 min for Claude/Codex; jumps >3% or reset to >=99.9% for Gemini) and taking the running-minimum envelope within each epoch eliminates all echo noise. Saturated windows (`<= 0.5%` remaining) are excluded.
- **Estimator:** Exact **Lawson-Hanson Non-Negative Least Squares (NNLS)** over non-overlapping windows (`30 min` for all 5h buckets and `codex-weekly`; `4 h` for `claude-7d` to overcome 1% step quantization), with **6-hour block-bootstrap (500 resamples)** for standard errors and 95% CIs. NNLS enforces physically valid `w >= 0` weights when `cache_read` and `out` are strongly collinear.
- **Token-kind notes:**
  - **Claude:** 99.96% of non-cached input is `cache_creation_input_tokens` (`26.5M` vs `0.02M` raw `input_tokens`), so `fresh_in` cannot be separated from `cache_write`; we fit `uncached_in = fresh_in + cache_write`.
  - **Codex & Gemini:** `cache_write` is `0.00M`; all three remaining kinds (`fresh_in`, `cache_read`, `out`) are fit separately.
  - **5h -> weekly scaling:** On Claude, `claude-5h / claude-7d` is a constant **`7.58x`** (`R² = 0.972`, `MAE = 0.44%` on 4h windows). On Gemini, `gemini-5h / gemini-weekly` is an exact **`4.00x`** (`empirical 4.05x`, `R² = 0.919` on 2h windows, avoiding `gemini-weekly`'s Dec 10–12 saturation). For job-level attribution on Claude and Gemini, deriving weekly rates from the much higher-resolution 5h NNLS fit (`w_5h / 7.582` for Claude, `w_5h / 4.0` for Gemini) eliminates 1% step noise on `out` weights while matching direct weekly fits within 1–5%. On Codex, both `5h` and `weekly` are fit directly by NNLS because `codex-5h` saturates more often on Astra.

### Table 1.1 — Fitted Exchange Rates (`%` of quota per 1M tokens) & Uncertainty

| Provider / Model | Token kind | 5h rate (%/1M) | 5h SE (95% CI) | Weekly rate (%/1M) | Direct weekly fit (SE) | Volume |
|---|---|---:|---|---:|---|---:|
| **Claude — Opus** | `uncached_in` | **14.86%** | `±2.29` (`10.7–19.7`) | **1.960%** | `3.35%` (`±0.48`) | 12.1M |
| | `cache_read` | **0.468%** | `±0.029` (`0.42–0.53`) | **0.0617%** | `0.063%` (`±0.016`) | 965.8M |
| | `out` | **70.51%** | `±14.13` (`43.9–100.7`) | **9.30%** | `3.57%` (`±4.73`)* | 2.95M |
| **Claude — Sonnet** | `uncached_in` | **15.37%** | `±2.22` (`11.0–20.4`) | **2.027%** | `1.02%` (`±1.36`)* | 12.3M |
| | `cache_read` | **0.253%** | `±0.045` (`0.18–0.35`) | **0.0334%** | `0.059%` (`±0.034`) | 453.6M |
| | `out` | **32.21%** | `±12.84` (`4.9–58.5`) | **4.25%** | `3.36%` (`±5.95`)* | 2.49M |
| **Claude — Haiku** | `uncached_in + out` | **12.56%** | `±3.43` (`6.5–20.0`) | **1.656%** | `1.79%` (`±1.58`) | 2.27M |
| **Codex — Sol** | `fresh_in` | **15.42%** | `±7.79` (`0.0–27.0`) | **3.601%** | *(direct)* `±1.93` | 5.05M |
| | `cache_read` | **0.970%** | `±0.128` (`0.65–1.19`) | **0.1211%** | *(direct)* `±0.025` | 305.7M |
| | `out` | **203.9%** | `±70.3` (`23.7–293.7`) | **35.65%** | *(direct)* `±19.9` | 0.91M |
| **Codex — Astra** | `fresh_in` | **43.82%** | `±29.9` (`0.0–83.7`) | **16.97%** | *(direct)* `±7.09` | 1.74M |
| | `cache_read` | **3.577%** | `±4.70` (`1.08–16.6`) | **0.6994%** | *(direct)* `±0.47` | 37.5M |
| | `out` | **2614%** | `±1075` (`0–3795`) | **231.4%** | *(direct)* `±150` | 0.14M |
| **Gemini — Hydrogen** | `fresh_in` | **3.55%** | `±0.99` (`1.86–6.21`) | **0.888%** | `0.61%` (`±0.87`) | 10.8M |
| | `cache_read` | **0.257%** | `±0.057` (`0.16–0.39`) | **0.0641%** | `0.083%` (`±0.042`) | 170.3M |
| | `out` | **37.67%** | `±10.25` (`10.1–54.0`) | **9.42%** | `10.62%` (`±6.44`) | 1.52M |
| **Gemini — Neon** | `fresh_in` | **11.42%** | `±2.50` (`2.25–15.1`) | **2.856%** | `2.76%` (`±2.54`) | 3.33M |
| | `cache_read` | **0.490%** | `±0.160` (`0.32–1.25`) | **0.1225%** | `0.137%` (`±0.082`) | 111.7M |
| | `out` | **50.46%** | `±13.84` (`33.6–84.9`) | **12.61%** | `6.70%` (`±8.10`) | 0.71M |

*\*On `claude-7d`, 1% step quantization is too coarse to separate `out` from `uncached_in` directly; `claude-5h / 7.582` resolves both cleanly. `codex-auto-review` (543 non-job turns, 3.0M fresh in) fits at `0.00%` on `fresh_in` and `cache_read` on `codex-weekly`, confirming it barely dents Codex quota.*

**Key findings from Table 1.1:**
- **Cache reads are NOT zero on any provider.** They cost `~1/30` to `~1/60` of uncached input per token, but because cache reads are 95–98% of all tokens, they still account for roughly **40–60%** of total quota burn.
- **Per-model separation is essential on all three providers:**
  - Opus burns **~1.8x** as much quota per cache-read token and **~2.2x** per output token as Sonnet.
  - Neon burns **~3.2x** as much per fresh-input token and **~1.9x** per cache-read token as Hydrogen.
  - Astra burns **~5–6x** as much quota per token as Sol (only active Dec 12–13, hence wider CIs).

### Table 1.2 — Held-Back Day Validation (By-Model NNLS vs Pooled)

| Bucket | Window | Held-back days | Pooled test `R²` | **By-model all `R²`** | **By-model test `R²`** | **Test MAE** | **Pred / Actual sum** |
|---|---|---|---:|---:|---:|---:|---:|
| `claude-5h` | 30 min (`n=184`) | Dec 12–13 (`n=45`) | +0.879 | **+0.951** | **+0.945** | **0.61%** | **0.989x** (`283.8 / 287.0%`) |
| `claude-7d` | 4 hr (`n=41`) | Dec 12–13 (`n=9`) | +0.961 | **+0.977** | **+0.991** | **0.20%** | **1.014x** (`39.5 / 39.0%`) |
| `gemini-5h` | 30 min (`n=51`) | Dec 10, 13 (`n=11`) | +0.477 | **+0.985** | **+0.958** | **0.44%** | **0.963x** (`70.7 / 73.4%`) |
| `gemini-weekly` | 30 min (`n=50`) | Dec 9, 13 (`n=33`) | +0.563 | **+0.877** | **+0.576*** | **0.54%** | **0.994x** (`42.0 / 42.2%`) |
| `codex-5h` | 30 min (`n=40`) | Dec 13 (`n=4`)† | -0.872 | **+0.957** | **+0.926** | **6.28%** | **0.852x** (`144.9 / 170.0%`) |
| `codex-weekly` | 30 min (`n=45`) | Dec 13 (`n=6`)† | -1.049 | **+0.955** | **+0.769** | **1.52%** | **1.058x** (`48.7 / 46.0%`) |

*\*`gemini-weekly` hit 0% saturation on Dec 10–12 (148 windows skipped), leaving only 17 train windows; using `gemini-5h / 4.0` gives `R² = 0.919` (`MAE = 0.71%`) on 2h windows.*
*†Astra only ran on Dec 12–13; holding back Dec 12–13 leaves zero Astra tokens in train (`test R² = -1.61`), whereas holding back Dec 13 validates Astra out-of-sample cleanly (`+0.926` 5h, `+0.769` weekly).*

---

## 2. Per-Job Quota Burn & Solo Validation

We applied the Table 1.1 rates to every session of all **510** merged jobs in `docs/metrics/jobs.jsonl` and wrote the full table to [`probes/H554-quota-burn/jobs_quota.csv`](../../probes/H554-quota-burn/jobs_quota.csv):
- **Inside monitor history dates (`in_history_window = True`):** **241 jobs** (**240 usable**, 99.6%; Claude `>= 12-04 21:00 UTC`, Codex `>= 12-05 03:50 UTC`, Gemini `>= 12-05 23:55 UTC`).
- **Outside monitor history dates (`in_history_window = False`, listed apart in `jobs_quota.csv`):** **269 jobs** (`207` with usable token counts whose rates are extrapolated backward for the larger proxy sample, `62` without transcripts).
- **Multi-provider jobs (`multi_provider = True`, `14` jobs):** Jobs returned from one provider and finished by another (notably `H530`: `22.17%` Codex Astra + `0.27%` Gemini Hydrogen; `H531`: `14.70%` Codex Astra + `0.30%` Gemini Hydrogen; `H506`: `18.10%` Codex + `0.16%` Claude). Each provider's share is recorded in `claude_weekly_pct`, `codex_weekly_pct`, and `gemini_weekly_pct`, and multi-provider jobs are excluded from single-model attribution so Astra's burn is never billed to Hydrogen.
- **Non-job share inside the history window:** On Claude, **58.9%** (`100.4%` wk) of total burn came from worker jobs and **41.1%** (`70.0%` wk) from non-job sessions (primarily the Opus integrator). On Codex, **92.7%** came from worker jobs and **7.3%** from non-job sessions. On Gemini, virtually **100%** came from worker jobs.

### Solo-job check against raw monitor deltas & H542
In `napkin-usage.jsonl`, almost every in-history job is tagged `shared-int` because the Claude integrator is always running — even for Gemini and Codex jobs on completely separate provider quotas. Checking directly against all local transcripts on disk, **55** in-history jobs were **true same-provider solo** (>99% of that provider's tokens during `[taken, done]` belonged to that job):

| Provider | Solo jobs | vs Monitor 5h (`R²` / MAE / Ratio) | vs H542 raw 5h (`R²` / MAE / Ratio) | vs H542 raw weekly (`R²` / MAE / Ratio) |
|---|---:|---|---|---|
| **Claude** | 18 | **`+0.968`** / `0.47%` / `0.957x` (`59.4 / 62.0%`) | **`+0.972`** / `0.43%` / `0.973x` | `+0.591`* / `0.32%` / `1.305x` (`7.8 / 6.0%`) |
| **Gemini** | 36 | **`+0.995`** / `0.34%` / `1.027x` (`175.7 / 171.0%`) | **`+0.994`** / `0.40%` / `1.028x` (`n=30`) | **`+0.926`** / `0.33%` / `1.012x` (`38.0 / 37.6%`) |
| **Codex** | 1 (`H544` Astra) | — *(5h saturated)* | `104.5%` vs `111.0%` (`0.942x`) | `16.35%` vs `17.0%` (`0.962x`) |

*\*Claude solo jobs were mostly small Sonnet jobs (`0.2–0.5%` weekly each), below `claude-7d`'s 1% step size, so 1% rounding dominates individual weekly deltas while 5h matches to `0.47%` MAE.*

---

## 3. Per-Model Comparison: Raw Tokens vs. Weekly-Quota Percent

Controlling for brief size (`log1p(touches_total_files) + h542_rubric`) across all **428** single-provider usable jobs (and checked on the **229** in-history jobs alone), plus pooled weekly-quota `%` per **100 useful app lines** (`app_lines_added * app_survival_14d` from H542, code jobs with >=10 useful lines):

| Model | Provider | N (all) | H549 Raw Tokens (vs Hydrogen) | **Weekly Quota % (vs Hydrogen, all)** | **Weekly Quota % (in-history only)** | **Weekly % / 100 useful app lines** | Code jobs (useful L) |
|---|---|---:|---:|---:|---:|---:|---:|
| **Sonnet** | Claude | 126 | 1.45x (#2) | **0.79x (#1)** | **0.70x (#1)** | **0.51%** (#2) | 82 (10,420 L) |
| **Hydrogen** | Gemini | 145 | 1.00x (#1) | **1.00x (#2)** | **1.00x (#2)** | **0.49%** (#1) | 53 (10,392 L) |
| **Opus** | Claude | 45 | 1.86x (#4) | **1.42x (#3)** | **1.70x (#3)** | **0.76%** (#3) | 22 (5,477 L) |
| **Neon** | Gemini | 42 | 1.55x (#3) | **3.17x (#4)** | **4.01x (#5)** | **1.45%** (#5) | 11 (4,828 L) |
| **Sol** | Codex | 68 | 2.42x (#5) | **3.68x (#5)** | **3.30x (#4)** | **1.40%** (#4) | 56 (12,510 L) |
| **Astra*** | Codex | 4* | ~1.94x | **~14x (#6)*** | **~12x (#6)*** | **13.76%** (#6)* | 2 (203 L) |

*\*Astra has only 2 single-provider merged jobs (`H540` 11.6%, `H544` 16.4%, median `13.97%` of Codex's week) plus 2 returned jobs finished by Hydrogen (`H530` 22.2% Codex, `H531` 14.7% Codex). Exact multiplier is noisy (`n=4`), but the order of magnitude (`~12–15x` Hydrogen) is unmistakable.*

**Why the ranking flips:**
1. **Sonnet** becomes #1 cheapest on the same brief (**0.79x** Hydrogen) because Claude's weekly bucket is ~1.9x more generous per cache-read token and ~2.2x more generous per output token on Sonnet than Gemini's is on Hydrogen.
2. **Opus** (**1.42x**, `0.76% / 100L`) is **more than 2x cheaper as a share of its provider's week than both Neon (`3.17x`, `1.45% / 100L`) and Sol (`3.68x`, `1.40% / 100L`)** — though remember the Opus integrator already uses ~41% of Claude's weekly bucket.
3. **Neon** jumps from 1.55x (raw tokens) to **3.17x** (weekly quota %) because Neon costs ~2–3x more Gemini quota per token *on top of* burning 1.55x more tokens.
4. **Sol** jumps from 2.42x to **3.68x** because Codex's weekly bucket is ~2x tighter per token than Gemini/Claude *on top of* Sol's 2.42x token volume.

---

## 4. Pre-Job Proxy Search in Weekly-Quota Percent

Rerunning H549's exact feature pool and newest-20% chronological holdout with target `log10(quota_weekly_pct)` (`n = 428` single-provider usable jobs: `342` train / `86` holdout; and checked on `n = 229` in-history jobs):

### Table 4.1 — Pooled proxy search (+ model factor)

| Proxy (all known pre-job) | Train `R²` | **Holdout `R²`** | **Holdout `rho`** | **Holdout Med err** |
|---|---:|---:|---:|---:|
| Model only (baseline) | +0.454 | +0.413 | +0.697 | 1.51x |
| **`log1p(touches_total_files)`** | +0.555 | +0.500 | **+0.733** | 1.42x |
| **`h542_rubric` (0–5)** | +0.551 | **+0.510** | +0.727 | 1.46x |
| `touches_code_files` | +0.535 | +0.482 | +0.721 | 1.46x |
| `log1p(touches_code_files)` | +0.526 | +0.489 | +0.733 | 1.46x |
| `folder_guides_lines` | +0.535 | +0.448 | +0.656 | 1.50x |
| `log1p(brief_words)` *(overfits again)* | +0.526 | +0.336 | +0.570 | 1.41x |
| **Best clean 2: `log1p(touches_total_files) + h542_rubric`** | **+0.574** | **+0.518** | **+0.729** | **1.41x** |
| *(same clean 2 on in-history jobs only, `n=229`)* | +0.654 | +0.451 | +0.731 | 1.42x |
| Naive train-best 2 (`brief_words + rubric`) | +0.602 | +0.470 | +0.645 | 1.40x |

### Table 4.2 — Per `For:` size class & per provider (`log1p(touches_total_files) + h542_rubric + model`)

| Stratum | N (tr / te) | Train med | Holdout med | Train `R²` | Holdout `R²` | Holdout `rho` | Med err |
|---|---:|---:|---:|---:|---:|---:|---:|
| `For: small` | 97 (78 / 19) | 0.37% | 0.51% | +0.190 | +0.015 | +0.176 | 1.57x |
| `For: medium` | 95 (76 / 19) | 1.11% | 0.70% | +0.492 | **+0.363** | **+0.724** | 1.65x |
| `For: large` | 52 (42 / 10) | 3.48% | 1.58% | +0.372 | **+0.599** | **+0.821** | 1.60x |
| **Gemini** (`hydrogen` + `neon`) | 187 (150 / 37) | — | — | +0.545 | **+0.559** | **+0.738** | **1.38x** |
| **Claude** (`sonnet` + `opus`) | 171 (137 / 34) | — | — | +0.327 | -0.222 | +0.553 | 1.74x |
| **Codex** (`sol` + `astra`) | 70 (56 / 14) | — | — | +0.219 | +0.108 | +0.445 | **1.24x** |

**Verdict:** `log1p(touches_total_files) + h542_rubric` **still ranks best** in weekly-quota percent, and holdout accuracy jumps from `R² = +0.353` (`1.64x`) to **`R² = +0.518` (`1.41x`)** because model choice is a huge, known-pre-job lever in quota percent.

### Scriptable Formula (for the integrator to read a brief as "% of provider's week")

```python
import math

# Pre-job expected % of that provider's weekly quota (holdout R^2 = +0.518, rho = +0.729, med err 1.41x)
# n_files = len(touches_predicted), rubric = H542 0-5 score
MODEL_OFFSET = {
    "sonnet":   -0.1014,  # 0.79x Hydrogen (Claude week)
    "hydrogen":  0.0000,  # 1.00x Hydrogen (Gemini week)
    "opus":     +0.1523,  # 1.42x Hydrogen (Claude week)
    "neon":     +0.5014,  # 3.17x Hydrogen (Gemini week)
    "sol":      +0.5663,  # 3.68x Hydrogen (Codex week)
    # "astra":  ~+1.15    # ~14x Hydrogen (Codex week; n=4, tentative)
}

def predict_weekly_quota_pct(n_files: int, rubric: int, model: str) -> float:
    log10_pct = -0.5006 + 0.1363 * math.log1p(n_files) + 0.0393 * rubric + MODEL_OFFSET[model]
    return 10 ** log10_pct
```

**Quick reference ("about N% of that provider's week"):**

| Brief shape | Sonnet (Claude) | Opus (Claude) | Hydrogen (Gemini) | Neon (Gemini) | Sol (Codex) |
|---|---:|---:|---:|---:|---:|
| `1 file, rubric 0` (typical `small`) | **0.31%** | 0.56% | **0.39%** | 1.25% | **1.45%** |
| `3 files, rubric 2` (light `medium`) | **0.45%** | 0.80% | **0.56%** | 1.79% | **2.08%** |
| `6 files, rubric 3` (typical `medium`) | **0.59%** | 1.06% | **0.75%** | 2.38% | **2.76%** |
| `10 files, rubric 5` (typical `large`) | 0.84% | **1.50%** | 1.06% | **3.37%** | **3.91%** |

*(To convert to 5-hour quota `%`, multiply Claude by `7.6x`, Gemini by `4.0x`, and Codex Sol by `~6.0x`.)*

---

## 5. Summary for William (One Line per Provider)

| Provider | Typical `small` | Typical `medium` | Typical `large` | Notes |
|---|---:|---:|---:|---|
| **Claude** | **0.34%** of week (`n=61`) | **0.65%** of week (`n=34`) | **1.65%** of week (`n=20`) | Worker jobs only; Opus integrator uses another ~41% of Claude's week. |
| **Gemini** | **0.40%** of week (`n=35`) | **0.99%** of week (`n=40`) | **3.46%** of week (`n=14`) | Hydrogen on small/med, Neon on large. |
| **Codex** | **1.18%** of week (`n=1`) | **2.44%** of week (`n=21`) | **4.23%** of week (`n=18`) | Sol median `4.18%` on large (`n=16`); Astra burns **~14–22%** per large job (`n=4`). |

No change to `tools/hopper_settings.toml`.
