# T368: Cost per Lasting Job per Model & Coder × Integrator Matrix

**References:** William (2026-12-13), passing on ChatGPT's review: *"Measure total cost through correction. Sol might spend more tokens initially but fewer overall once subsequent repairs are included ... optimize for cost per successfully solved problem, not cost per completed job"*; *"Reanalyse the Gemini stretch. Build a coder–integrator matrix to see which pairings produce the fewest errors."*
**Builds on:** H542 ([`job-quality-probe.md`](job-quality-probe.md)), H550/H552 ([`T359-correction-causes.md`](T359-correction-causes.md)), H554 ([`T362-quota-burn.md`](T362-quota-burn.md)), and H558 (`docs/metrics/jobs.jsonl` backfilled attribution).
**Probe:** [`probes/H561-cost-per-lasting-job/`](../../probes/H561-cost-per-lasting-job/README.md) (pure Python stdlib, rerunnable in ~1 s from a clean checkout).

---

## Short Answer

1. **Does the per-model cost ranking change when correction costs are added?**
   - **Per job: No.** Across all 322 single-provider jobs in the H542/H550 audited window (`H200`–`H540`, priced in H554 weekly-quota `%`), every model keeps its exact plain-cost rank:
     **Sonnet (`0.622% → 0.629%`, `+1.1%`) < Hydrogen (`0.748% → 0.884%`, `+18.1%`) < Opus (`1.580% → 1.610%`, `+1.9%`) < Sol (`2.921% → 2.960%`, `+1.3%`) < Neon (`4.196% → 4.305%`, `+2.6%`) < Astra (`13.966% → 13.966%`, `n=2`).**
   - **Two narrow sub-table flips occur — both driven by one single brief-gap repair (`H503`):** `H371` (Hydrogen, Touches tier `4–5`) had a polar-copy `brief` gap repaired by `H503` (a multi-provider Astra+Opus job costing **`7.94%`** weekly). Including `H503` flips **Hydrogen and Sonnet** on weekly `%` per 100 app lines (`0.493% → 0.582%` vs. Sonnet `0.568% → 0.575%`) and flips **Hydrogen and Opus** inside Touches tier `4–5` (`1.237% → 2.427%` vs. Opus `2.330% → 2.404%`, `n=7` large Hydrogen jobs). Without that one brief-gap repair (or on `coder`-only faults), **zero** rankings flip anywhere.
2. **Is Sol's higher first cost paid back by fewer repairs?**
   - **No — not even close.** Real `coder + brief` corrections are rare across every model (19 direct + 11 post-H200 origin-traced pairs across 338 jobs), so repair overhead is only **1.1%–2.6%** of upfront cost for every model except Hydrogen's single `H371→H503` outlier (`5.0%` without `H503`). A ~1–5% repair savings cannot pay back Sol's **1.85×–4.7×** upfront weekly-quota premium (`2.960%` lasting vs. Sonnet `0.629%`, Hydrogen `0.884%`, Opus `1.610%`). Sol stays **1.4×–4.8×** more expensive than Sonnet, Hydrogen, and Opus inside every Touches score tier (`0–1`, `2–3`, and `4–5`), and only beats Neon (`6.285%`) and Astra (`16.352%`, `n=1`) in tier `4–5`. Even in raw tokens, Sol (`10.19M` lasting) is still `1.76×` Sonnet (`5.78M`) and `2.37×` Hydrogen (`4.30M`).
3. **Can the integrator axis be separated from our historical data?**
   - **No.** Every merge since H200 (**358/358 = 100%**) was performed by **Opus (`claude-opus-5-5`)**, so the merge-integrator axis has zero variation.
   - For the **brief-writer axis**, recovering git `Co-Authored-By` trailers and local transcripts resolves all 17 `unknown` entries from H558: **326/358 (91.1%)** were written by **Opus**, **29 (8.1%)** by the automated `hopper` feedback-digest template, **2 (0.6%)** by the Gemini integrator (`integrator-gemini-1209-2130`, confirmed as **`gemini-4-neon-medium`** in `~/.gemini/antigravity-cli/brain/d5b7c300-0a97-4109-8d60-7d31d572461b/`), and **1 (0.3%)** revised by **Sonnet** (`H341`). The Gemini integrator merged **0** jobs and wrote only `H408` (Opus coder, feature, 476 app lines, 0 corrections) and `H409` (Sonnet coder, spike, 0 app lines, 0 corrections). With `n=2` Gemini briefs and `n=1` Sonnet brief — and `hopper` confounded by job kind (feedback digests) — the integrator axis cannot be separated without a controlled bake-off (designed in Section 3.4).
4. **Routing recommendation (no change to `tools/hopper_settings.toml`):**
   - Keep `sonnet` and `hydrogen` as the workhorses for Touches `0–1` and `2–3`; prefer **`opus`** (or `sonnet` where capable) over **`neon`** and **`astra`** on Touches `4–5` whenever Claude's weekly budget allows (remembering the Opus integrator uses ~41% of Claude's week); use **`sol`** as overflow when Claude/Gemini are near their floors, not as a quality-payback upgrade; and hold `astra` out of default `large` routing until a bake-off justifies its ~14% weekly-quota burn per job.

---

## 1. Method & Cross-Agent Comparison Scale

### Cohort & Data Sources
- **All jobs since H200:** `358` merged jobs (`H200`–`H560`) in `docs/metrics/jobs.jsonl` are written to [`per_job_lasting_cost.csv`](../../probes/H561-cost-per-lasting-job/per_job_lasting_cost.csv).
- **Audited correction window:** H542/H550/H552 audited `338` jobs (`H200`–`H540`, excluding late-merged `H509`). Jobs after `H540` (`H541`–`H560`) were not in H542's 14-day blame window, so all lasting-cost averages use the **H200–H540** window (`n = 338`).
- **Primary single-provider cohort (`n = 322`):** Excludes `13` `multi_provider` jobs (where one provider started and another finished — e.g. `H530`/`H531` burned `36.9%` of Codex's week on Astra before Hydrogen finished them for `0.6%` Gemini, and `H503` burned `6.37%` Codex Astra + `1.56%` Claude Opus), `2` jobs without H554 NNLS quota (`H206`, `H302`), and `1` `codex-auto-review` job (`H308`). Sensitivity checks including `multi_provider` (`n = 335`) and restricting to code-only jobs (`app_lines_added > 0`, `n = 259`) are reported alongside and do not change any conclusion.
- **Touches score tiers (P109 / `tools/job.py`):** `0–1 (small)`, `2–3 (medium)`, `4–5 (large)`, taken directly from `jobs.jsonl["score"]`.

### Quota Source & Cross-Agent Scale
- **Why H554 NNLS `%` instead of raw `jobs.jsonl` deltas:** In `jobs.jsonl`, `quota_5h` and `quota_weekly` are raw monitor deltas (`0.01 = 1%`), which suffer from 1% step quantization, concurrent-job overlap, and 28 missing Gemini jobs (`H329`–`H381`). H554's `jobs_quota.csv` provides transcript-derived NNLS-attributed `quota_5h_pct`, `quota_weekly_pct`, and `tokens_total` validated at `R² = 0.995` (Gemini) and `R² = 0.968` (Claude) on solo jobs.
- **Comparing across agents:** When a job on Provider A is repaired by a later job on Provider B (for example, `H317` Neon fixed by `H330` Hydrogen and `H516` Sol), we sum both in **% of each agent's own weekly subscription budget** (`1%` of Claude's week = `1%` of Gemini's week = `1%` of Codex's week). That is an **equal-budget-share** unit: each subscription is a weekly budget William buys, and repairing a bug consumes that share of the repairing agent's weekly capacity. We also report **5-hour `%`** (not directly comparable across providers because `5h / weekly` is `7.58×` on Claude, `4.00×` on Gemini, and `~6–10×` on Codex) and **raw tokens (`M`)** where known.

### Correction Cost Attribution (`coder` and `brief` Only)
- From `probes/H550-correction-causes/pairs.csv`, we include:
  - **Direct faults:** `cause in ('coder', 'brief')` → attributed to `source_job` (`19` pairs).
  - **Origin-traced faults (H552):** `cause in ('inherited', 'nearby')` with `origin_cause in ('coder', 'brief')` → attributed to `origin_job` (`11` post-H200 pairs; `14` pairs trace to `before H200` and are excluded from H200+ jobs).
  - **Excluded:** `william` / design changes (`28` pairs), `feature` (`73`), `external` Godot limits (`3`), `unclear` (`1`).
- **Splitting multi-target correcting jobs by lines:** When a correcting `later_job` fixes several jobs, its full quota (`quota_weekly_pct`, `quota_5h_pct`, `tokens_total`) is split proportionally by `lines_changed`:
  - `H516` (Sol, `2.965%` wk, 53 lines): `H317` Neon `25/53` (`1.399%`), `H503` Opus `18/53` (`1.007%`), `H371` Hydrogen `7/53` (`0.392%`), `H496` Opus `3/53` (`0.168%`).
  - `H383` (Hydrogen, `0.747%` wk, 4 lines): `H378` Hydrogen `3/4` (`0.560%`), `H375` Neon `1/4` (`0.187%`).
  - All other priced correcting jobs (`H225`, `H325`, `H330`, `H385`, `H417`, `H476`, `H498`, `H503`, `H510`, `H527`, `H529`, `H543`) repaired a single post-H200 target job (100% share).
- **Unpriced `small-fixes:` / `direct:` commits:** `5` tiny commits (`1–7` lines each, fixing `H207`, `H217`×2, `H281`, `H282`, `H310`) have no `H###` quota row. They are counted in fault totals and tested in a sensitivity check imputing `0.35%` weekly (typical small job) each — moving no model by more than `0.022%` weekly.

---

## 2. Cost per Lasting Job: Per Model & Per Touches Score Tier

### Table 2.1 — Per Model: Plain vs. Lasting Cost (Primary Single-Provider H542 Cohort, `n = 322`)

| Model | Jobs (`n`) | Plain mean (wk %) | **Lasting mean (wk %)** | `+Corr` (wk %) | Overhead | Coder-only lasting (wk %) | Plain → Lasting median (wk %) | Plain → Lasting / 100 app L | 5h % (own scale) | Raw tokens (`M`) | Faults (`c/b/u`)* |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **Sonnet** | 120 | `0.622%` (#1) | **`0.629%`** (#1) | `+0.007%` | `+1.1%` | `0.625%` | `0.472% → 0.472%` | `0.568% → 0.575%` (#1) | `4.72% → 4.78%` | `5.72 → 5.78` | `2c / 2b / 0u` |
| **Hydrogen** | 81 | `0.748%` (#2) | **`0.884%`** (#2) | `+0.135%` | `+18.1%` | `0.781%` | `0.617% → 0.617%` | `0.493% → 0.582%` (#2) | `2.99% → 3.81%` | `3.96 → 4.30` | `4c / 3b / 1u` |
| **Opus** | 32 | `1.580%` (#3) | **`1.610%`** (#3) | `+0.030%` | `+1.9%` | `1.585%` | `1.151% → 1.186%` | `0.788% → 0.803%` (#3) | `12.00% → 12.13%` | `11.95 → 12.04` | `3c / 1b / 2u` |
| **Sol** | 67 | `2.921%` (#4) | **`2.960%`** (#4) | `+0.039%` | `+1.3%` | `2.960%` | `2.496% → 2.496%` | `1.286% → 1.303%` (#5) | `18.58% → 18.79%` | `9.93 → 10.19` | `4c / 1b / 3u` |
| **Neon** | 20 | `4.196%` (#5) | **`4.305%`** (#5) | `+0.109%` | `+2.6%` | `4.305%` | `2.557% → 2.557%` | `1.041% → 1.068%` (#4) | `16.78% → 17.35%` | `16.93 → 17.32` | `3c / 0b / 0u` |
| **Astra** | 2 | `13.966%` (#6) | **`13.966%`** (#6) | `+0.000%` | `0.0%` | `13.966%` | `13.966% → 13.966%` | `13.692% → 13.692%` (#6) | `91.55% → 91.55%` | `7.15 → 7.15` | `0c / 0b / 0u` |

*\*`c` = distinct `coder` correcting jobs, `b` = distinct `brief` correcting jobs, `u` = unpriced `small-fixes:`/`direct:` commits included in `c+b` count. Note: `H299` (missing model in `jobs.jsonl`, `agent=codex`, Dec 5) is recovered as `sol` from `jobs_quota.csv` (`+1.614%` via `H385`).*

### Sensitivity Checks (All Confirm the Same Ranking)

| Check | Sonnet | Hydrogen | Opus | Sol | Neon | Astra (`n=2`) | Rank change? |
|---|---:|---:|---:|---:|---:|---:|---|
| **Primary (`n=322`)** | `0.629%` | `0.884%` | `1.610%` | `2.960%` | `4.305%` | `13.966%` | None |
| **Without `H503` on `H371` (`-7.94%` brief outlier)** | `0.629%` | `0.786%` (`+5.0%`) | `1.610%` | `2.960%` | `4.305%` | `13.966%` | None (and Hydrogen stays #1 per 100L: `0.517%` vs `0.575%`) |
| **Imputing `0.35%` wk per unpriced small-fix (`5` commits)** | `0.629%` | `0.888%` | `1.632%` | `2.976%` | `4.305%` | `13.966%` | None |
| **Code-only jobs (`app_lines_added > 0`, `n=259`)** | `0.633%` | `1.037%` | `1.843%` | `3.065%` | `5.011%` | `13.966%` | None |
| **Including `multi_provider` jobs (`n=335`, incl. `H503`)** | `0.891%` | `1.314%` | `1.832%` | `3.048%` | `4.305%` | `13.966%` | None |

### Table 2.2 — Per Touches Score Tier × Model (Weekly Quota %, Plain → Lasting)

| Touches Tier | Model | `n` | Plain mean | **Lasting mean** | Overhead | Coder-only lasting | Faults (`c/b`) | Rank change in tier? |
|---|---|---:|---:|---:|---:|---:|---|---|
| **0–1 (`small`)** | **Sonnet** | 74 | `0.511%` | **`0.520%`** | `+1.6%` | `0.517%` | `2c / 1b` | No |
| *tier total: `n=164`* | **Hydrogen** | 50 | `0.621%` | **`0.621%`** | `0.0%` | `0.621%` | `0c / 1b` | No |
| *`0.906% → 0.909%`* | **Opus** | 9 | `0.845%` | **`0.845%`** | `0.0%` | `0.845%` | `0c / 0b` | No |
| *(`+0.4%` ovh)* | **Neon** | 5 | `1.385%` | **`1.385%`** | `0.0%` | `1.385%` | `0c / 0b` | No |
| | **Sol** | 26 | `2.505%` | **`2.505%`** | `0.0%` | `2.505%` | `1c / 1b` | No |
| **2–3 (`medium`)** | **Sonnet** | 34 | `0.660%` | **`0.666%`** | `+1.0%` | `0.660%` | `0c / 1b` | No |
| *tier total: `n=89`* | **Hydrogen** | 24 | `0.872%` | **`0.982%`** | `+12.6%` | `0.982%` | `4c / 0b` | No |
| *`1.355% → 1.399%`* | **Neon** | 3 | `1.251%` | **`1.251%`** | `0.0%` | `1.251%` | `0c / 0b` | No (`n=3`) |
| *(`+3.2%` ovh)* | **Opus** | 10 | `1.266%` | **`1.266%`** | `0.0%` | `1.266%` | `0c / 0b` | No |
| | **Sol** | 17 | `2.897%` | **`2.957%`** | `+2.1%` | `2.957%` | `1c / 0b` | No |
| | **Astra** | 1 | `11.581%` | **`11.581%`** | `0.0%` | `11.581%` | `0c / 0b` | No (`n=1`) |
| **4–5 (`large`)** | **Sonnet** | 12 | `1.196%` | **`1.196%`** | `0.0%` | `1.196%` | `0c / 0b` | No |
| *tier total: `n=69`* | **Opus** | 13 | `2.330%` | **`2.404%`** | `+3.2%` | `2.343%` | `3c / 1b` | **Up #3 → #2** (passes Hydrogen) |
| *`3.250% → 3.439%`* | **Hydrogen** | 7 | `1.237%` | **`2.427%`** | `+96.2%` | `1.237%` | `0c / 2b` | **Down #2 → #3** (`H371→H503` brief gap) |
| *(`+5.8%` ovh)* | **Sol** | 24 | `3.389%` | **`3.456%`** | `+2.0%` | `3.456%` | `2c / 0b` | No |
| | **Neon** | 12 | `6.103%` | **`6.285%`** | `+3.0%` | `6.285%` | `3c / 0b` | No |
| | **Astra** | 1 | `16.352%` | **`16.352%`** | `0.0%` | `16.352%` | `0c / 0b` | No (`n=1`) |

### Does Sol's Higher First Cost Pay Back?
**No.** ChatGPT's hypothesis (*"Sol might spend more tokens initially but fewer overall once subsequent repairs are included"*) is refuted by the data for two independent reasons:
1. **Correction overhead is tiny across all models.** Across `322` jobs, total `coder + brief` correction quota is only `16.5%` weekly vs. `478.1%` weekly of initial job quota (**`3.4%` overall overhead** — and only **`1.8%`** without the single `H371→H503` brief-gap outlier). Even if a model achieved a literal `0.0%` correction rate, it could only save `~1–5%` over Sonnet, Opus, or Hydrogen.
2. **Sol's upfront cost gap is 1.4× to 4.8×, and Sol itself still has 1.3% repair overhead** (`4` coder faults + `1` brief gap across `67` jobs, including `H430→H510` `+1.02%` and `H299→H385` `+1.61%`). Sol's lasting cost per job (`2.960%`) is **4.7× Sonnet**, **3.3× Hydrogen**, and **1.84× Opus**; even within tier `4–5 (large)`, Sol (`3.456%`) is still **2.9× Sonnet** and **1.44× Opus** — only beating **Neon** (`6.285%`, where `H317` alone burned `28.0%` + `2.0%` repairs) and **Astra** (`16.352%`, `n=1`).

---

## 3. Coder × Integrator Matrix & Reanalysis of the Gemini Stretch

### 3.1 What Actually Happened in the Gemini Integrator Stretch
- **Lock window:** `integrator-gemini-1209-2130` held the integrator lock from `2026-12-09 21:30` to `2026-12-10 06:35` (`-06:00`).
- **Merges:** **0** (confirming H558: every merge since H200 — **358/358** after resolving H558 and H560 — was performed by **Claude Opus 5.5**).
- **Briefs written:** Checking `~/.gemini/antigravity-cli/brain/` finds **exactly one** Gemini integrator session in the entire history: `d5b7c300-0a97-4109-8d60-7d31d572461b`, running **`gemini-4-neon-medium`**. It wrote **2 briefs** (`H408` and `H409`), left them uncommitted at handover, and `comitatus-03` (Opus) committed them at `5184088a` (*"Written by integrator-gemini-1209-2130, committed by comitatus-03 after the lock hand-over"*):
  - **`H408`** (T312 board history, `feature`, coded by **Opus 5.5**, `476` app lines added, `2.72%` weekly, merged by Opus): **0** `coder`/`brief` corrections (and 0 H542 `(a)+(b)`).
  - **`H409`** (T325 thread preview, `spike`, coded by **Sonnet 5.5**, `0` app lines added, `1.39%` weekly, merged by Opus): **0** `coder`/`brief` corrections.
- **Recovering H558's `unknown` brief writers:** Of the `17` H200+ jobs whose `brief_integrator_model` was `unknown` or `None` in `jobs.jsonl`:
  - `14` (`H319`, `H449`–`H459`, `H558`, `H560`) have `Co-Authored-By: Claude Opus 5.5` in the git commit that added their handoff file (`476a6195`, `d403bf2a`, `57afa8e0`, `bb60b7ea`; H558 missed them because they were multi-brief commits or renamed).
  - `2` (`H408`, `H409`) are `gemini-4-neon-medium` (`d5b7c300` + `5184088a`).
  - `1` (`H272`) was generated from the `tools/job.py` template by `H269` (`hopper-template`).
  - `1` (`H341`, coded by Sonnet 5.5, `98` app lines, `0` corrections) was drafted by Opus (`9408b499`) and revised by Sonnet (`76e1a8a1`, `claude-sonnet-5-5`).

### 3.2 Coder × Brief-Writer Matrix (H542/H550 Audited Window, `n = 338`, Recovered Models)

| Coder | Brief Writer | Jobs (`n`) | Code jobs | App lines | `coder` | `brief` | `coder+brief` | `C+B / job` | `C+B / 1k L` | `coder / 1k L` | Reliability |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **Sonnet** | `claude-opus-5-5` | 115 | 95 | 13,534 | 2 | 2 | 4 | **0.035** | **0.30** | 0.15 | Main cell (best `n >= 20`) |
| **Sol** | `claude-opus-5-5` | 69 | 59 | 15,625 | 4 | 1 | 5 | 0.072 | **0.32** | 0.26 | Main cell |
| **Neon** | `claude-opus-5-5` | 20 | 16 | 8,059 | 3 | 0 | 3 | 0.150 | 0.37 | 0.37 | Small fault count (`3`) |
| **Hydrogen** | `claude-opus-5-5` | 68 | 61 | 13,218 | 4 | 3 | 7 | 0.103 | 0.53 | 0.30 | Main cell |
| **Opus** | `claude-opus-5-5` | 31 | 24 | 6,193 | 4 | 1 | 5 | **0.161** | **0.81** | 0.65 | Worst `n >= 20` cell (small counts) |
| **Hydrogen** | `hopper` (template) | 14 | 3 | 33 | 0 | 0 | 0 | 0.000 | 0.00 | 0.00 | Confounded: digests only |
| **Sonnet** | `hopper` (template) | 11 | 6 | 27 | 0 | 0 | 0 | 0.000 | 0.00 | 0.00 | Confounded: digests only |
| **Astra** | `claude-opus-5-5` | 2 | 2 | 204 | 0 | 0 | 0 | 0.000 | 0.00 | 0.00 | `n=2` (too small) |
| **Opus** | `gemini-4-neon-medium` | **1** | 1 | 476 | 0 | 0 | 0 | 0.000 | 0.00 | 0.00 | `n=1` (`H408`, too small) |
| **Sonnet** | `gemini-4-neon-medium` | **1** | 0 | 0 | 0 | 0 | 0 | 0.000 | — | — | `n=1` (`H409` spike, too small) |
| **Sonnet** | `claude-sonnet-5-5` | **1** | 1 | 98 | 0 | 0 | 0 | 0.000 | 0.00 | 0.00 | `n=1` (`H341`, too small) |
| *Other `n=1` cells* | (`hopper`/Opus/Sol, `codex-auto-review`, `unknown`) | 5 | 2 | 888 | 0 | 0 | 0 | 0.000 | 0.00 | 0.00 | `n=1` each (too small) |

### 3.3 Coder × Merge-Integrator Matrix (H542/H550 Audited Window, `n = 338`)

Because **100% of merges (`338/338` in H542, `358/358` in H200–H560)** were performed by **`claude-opus-5-5`**, the merge-integrator matrix has only one column (`claude-opus-5-5`):

| Coder | Merge Integrator | Jobs (`n`) | Code jobs | App lines | `coder` | `brief` | `coder+brief` | `C+B / job` | `C+B / 1k L` | `coder / 1k L` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Sonnet** | `claude-opus-5-5` | 128 | 102 | 13,659 | 2 | 2 | 4 | **0.031** | **0.29** | 0.15 |
| **Sol** | `claude-opus-5-5` | 70 | 60 | 15,645 | 4 | 1 | 5 | 0.071 | 0.32 | 0.26 |
| **Neon** | `claude-opus-5-5` | 20 | 16 | 8,059 | 3 | 0 | 3 | 0.150 | 0.37 | 0.37 |
| **Hydrogen** | `claude-opus-5-5` | 83 | 64 | 13,251 | 4 | 3 | 7 | 0.084 | 0.53 | 0.30 |
| **Opus** | `claude-opus-5-5` | 33 | 25 | 6,669 | 4 | 1 | 5 | **0.151** | **0.75** | 0.60 |
| **Astra** | `claude-opus-5-5` | 2 | 2 | 204 | 0 | 0 | 0 | 0.000 | 0.00 | 0.00 |
| *Other (`n=1` each)* | `claude-opus-5-5` | 2 | 2 | 868 | 0 | 0 | 0 | 0.000 | 0.00 | 0.00 |

### 3.4 Verdict on the Integrator Axis, Confounders, and Bake-Off Design
- **Can the integrator axis be separated from our data?** **No.**
  - Merge integrator has **zero** contrast (100% Opus).
  - Brief writer has **91% Opus**, **8% `hopper`** (strictly feedback-digest template jobs with `0–20` app lines — completely confounded by job kind), and only **`n=2` Gemini Neon** briefs + **`n=1` Sonnet-revised** brief.
  - Even within the Opus-briefed column (where `n >= 20`), the best cell (`Sonnet × Opus`: `0.035/job`, `0.30/1kL`, `n=115`) and worst cell (`Opus × Opus`: `0.161/job`, `0.81/1kL`, `n=31`) differ by only `4` vs `5` total faults (`p > 0.20` on Fisher/Poisson tests) and are heavily confounded by **job mix and era**: Opus and Neon were routed the hardest `large` / `4–5` jobs (early architecture, fillets, polar rows), whereas Sonnet took mostly `0–1` and `2–3` jobs after P89/P93 hardened the tests and brief format.
- **What bake-off would actually separate the integrator axis?**
  1. **Scope:** 20–30 medium/large (`Touches score 2–5`) code jobs, split across **2 integrator models** (e.g., `claude-opus-5-5` vs. `gemini-4-neon-medium` or `gpt-6.2-sol`) holding the lock for alternating 10–15 job blocks (briefing **and** merging their own block, or better: a 2×2 split where brief-writer and merger alternate independently).
  2. **Coder balance:** Keep T367's randomized routing active (or alternate `sonnet`/`opus` vs. `hydrogen`/`sol`) so every `(coder_family, integrator_family)` cell gets `n >= 5–8` code jobs of comparable Touches tier — directly testing the "same-family blind spot" (`Claude × Claude` vs. `Claude × non-Claude` and `non-Claude × Claude`).
  3. **Outcome measure:** Track `brief_integrator_model` and `merge_integrator_model` (already automated by H558), review returns/questions, integrator quota burn (Opus integrator currently uses ~41% of Claude's week!), and 14-day H550-style `coder`/`brief` fault attribution.

---

## 4. Routing Suggestion (No Change to `tools/hopper_settings.toml`)

Based on lasting weekly-quota cost per job and per Touches score tier (Table 2.2), **without touching `tools/hopper_settings.toml`** in this job:

1. **Touches `0–1` (`small`):** Keep **`gemini:hydrogen`** (`0.621%`) and **`claude:sonnet`** (`0.520%`) as the primary pair. Avoid sending small jobs to `sol` (`2.505%`, `4–5×` costlier with zero payback).
2. **Touches `2–3` (`medium`):** Prefer **`claude:sonnet`** (`0.666%`) and **`gemini:hydrogen`** (`0.982%`) ahead of **`codex:sol`** (`2.957%`, `3–4.4×` costlier). Use `sol` as overflow when Gemini and Claude are near their quota floors.
3. **Touches `4–5` (`large`):** **`claude:sonnet`** (`1.196%`, `n=12`) and **`claude:opus`** (`2.404%`, `n=13`) beat **`codex:sol`** (`3.456%`, `n=24`), **`gemini:neon`** (`6.285%`, `n=12`), and **`codex:astra`** (`16.352%`, `n=1`) on lasting weekly-quota cost. Because the Opus integrator consumes ~41% of Claude's weekly budget, a practical order for `large` is `["claude:opus", "codex:sol", "gemini:gemini-4-neon-medium"]` (or keep `neon` ahead of `sol` only when Codex's weekly bucket is tighter than Gemini's) — and **keep `astra` out of default `large` routing** (`~14–22%` of Codex's entire week per job) until a small targeted bake-off shows a task class where only Astra succeeds.
4. **Keep T367's 10% random routing** running so `sonnet` on `4–5` and `astra` / `neon` / `opus` accumulate clean, unconfounded lasting-cost samples.
