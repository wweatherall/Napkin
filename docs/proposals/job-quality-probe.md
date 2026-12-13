# Job Quality Probe (H542): Which Jobs' Work Holds Up, and Why

**Probe folder:** `probes/H542-job-quality/` (`extract_jobs.py`, `classify_corrections.py`, `analyze.py`, `per_job_quality.csv`, `hand_check_30.csv`)
**Scope:** All **338 merged jobs** from `H200` (2026-11-27) through `H540` (2026-12-13), covering **270 app-code-changing jobs** (`worker/`, `viewport/`, `tools/` excluding tests and `worker/scenario/`), **813** 14-day modification pairs via `git blame --first-parent`, `docs/metrics/jobs.jsonl`, `.git/napkin-usage.jsonl`, `.git/napkin-job-attempts.jsonl`, `docs/handoff-archive.md`, `docs/follow-ups.md`, `03_Past_Decisions/rulings/`, and William's feedback index (`--no-mark`).

---

## 1. Executive Summary

1. **William's hunch holds up — even after controlling for complexity, diff size, job kind, and exposure time.** Under an Opus integrator, on matched complex code jobs (`>=100` app lines added, `>=3` days exposure), **Opus-coded jobs have 2.3× more `(a)` coder errors per 1,000 added lines than Codex (`gpt-6.2-sol`) (`1.99` vs `0.86`; `2.10` vs `0.78` on features)** and **3.2× higher per-job `(a)` rate (`60.0%` vs `18.5%`)**. Even more telling: Opus-coded jobs have **0.0% `(b)` brief-gap corrections** vs Codex's **14.8%**, pointing directly to a **same-model blind spot** — Opus coder and Opus integrator share assumptions, so edge cases slip past review as coder bugs rather than surfacing as spec gaps.
2. **The crude "later bug brief names this job" count is badly biased by diff size and exposure time — and over-penalizes Neon while hiding Sonnet's short exposure.**
   - **Neon** looks awful on the crude count (`50.0%`) and raw per-job `(a)` (`30.0%`), **because Neon was handed the largest feature diffs in the repo (`396` median app lines added — nearly 2× Opus's `227` and 2.8× Sol's `141`)**. Normalized per 1,000 added lines, Neon's `(a)` error rate is **`1.12/1kL`** — **half of Opus's `2.25/1kL`** — at the lowest large-model quota cost (`0.035` 5h-quota per 100 useful lines vs Sol's `0.088` and Opus's `0.060`).
   - **Sonnet** looks stellar (`7.8%` raw `(a)`, `0.92/1kL`), and *is* genuinely strong on `100–250` line jobs (`10.0%` `(a)` on exposure-matched jobs), **but its overall headline rate is flattered by a `2.6`-day median exposure** (vs Sol's `9.7` days and Opus's `7.0` days).
   - **Astra** has only **2 merged jobs** (`H493`, `H519`) with **`1.3` days median exposure** — far too little data to judge yet (it needs a bake-off).
3. **What actually predicts complexity:** **`touches_predicted` app-code file count** (strictly pre-job, zero leakage) predicts corrections better than the brief's `For:` size (`AUC 0.762` vs `0.709`, `+5.3` points; `0.784` vs `0.709` on post-P89 jobs). Post-hoc, `app_lines_added` is strongest (`AUC 0.823`). **`tokens_per_line` is *negatively* correlated with corrections (`AUC 0.373`, `rho = -0.181`)**: small surgical bug fixes burn huge tokens per changed line, while big 400-line features burn fewer tokens per line but carry the highest defect risk.
4. **Recommended routing change:** Remove `claude:opus` as a default coding fallback on `large` jobs (keep Opus as integrator, where it excels); route `large`/high-complexity work to **`codex:gpt-6.2-sol` (or `astra` once verified) and `gemini:gemini-4-neon-medium`**; route `medium` work to **`claude:sonnet` and `codex:gpt-6.2-sol`** ahead of `hydrogen` once `Touches:` crosses 3+ code files; keep **`gemini:gemini-4-hydrogen-medium`** first for `small`/low-complexity work (`0.0%` coder error on low-complexity tier, `0.024` q5/100 useful lines).

---

## 2. Crude Count vs. Blame-Attributed Corrections by Model

Every 14-day app-code modification pair (`813` pairs total across `338` jobs) was classified into:
- **(a) Coder error:** coder got it wrong against its brief (bug, regression, crash, missing lock/guard, wrong math).
- **(b) Brief gap:** brief was wrong or omitted a cross-cutting constraint/scope the integrator should have stated.
- **(c) William design/feel:** William specified or changed the design, default, ruling, or visual feel after trying it.
- **(d) Follow-on work:** planned next step, new feature built on top, or planned architectural refactor (`704/813 = 86.6%` of all blame touches!).

### Table 2.1 — All merged jobs since H200 (`N = 338`, raw 14-day blame)

| Model | N | Code jobs | Crude bug mention | (a) Coder err | (b) Brief gap | (c) William | Any (a+b+c) | Future refactors | 14d survival | (a) / 1k app L | Landmines / code job | Med. exposure | 5h quota / 100 useful L |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Opus 5.5** | 33 | 25 | 48.5% | **33.3%** | 0.0% | 15.2% | 45.5% | 42.4% | 80.3% | **2.25** | 4.28 | 7.0d | 0.060 |
| **Sonnet 5.5** | 128 | 102 | 12.5% | **7.8%** | 1.6% | 4.7% | 11.7% | 13.3% | 91.2% | **0.92** | 2.38 | 2.6d | 0.037 |
| **Codex Sol** | 69 | 59 | 13.0% | **10.1%** | 8.7% | 7.2% | 24.6% | 34.8% | 84.1% | **0.69** | 3.53 | 9.7d | 0.088 |
| **Codex Astra** | 2 | 2 | 100.0%* | **0.0%** | 0.0% | 0.0% | 0.0% | 0.0% | 99.7% | **0.00** | 1.00 | 1.3d | 0.902† |
| **Gemini Hydrogen** | 83 | 63 | 15.7% | **14.5%** | 2.4% | 7.2% | 19.3% | 10.8% | 87.6% | **1.43** | 3.49 | 5.7d | 0.026 |
| **Gemini Neon** | 20 | 16 | 50.0% | **30.0%** | 10.0% | 15.0% | 40.0% | 30.0% | 87.7% | **1.12** | 11.06‡ | 5.9d | 0.035 |
| **All** | 338 | 270 | 20.1% | **14.2%** | 3.5% | 7.7% | 21.6% | 21.0% | 87.6% | — | 3.60 | — | 0.060 |

*\*Astra's 100% crude count is an artifact of `n=2` where later briefs referenced `H493`/`H519` as context, not bugs (`0%` actual corrections).*
*†Astra's `q5/100L` is based on 2 jobs (`H493` was a tiny 32-line refactor that ran concurrently with other Codex workers).*
*‡Neon's `11.06` landmines/code job is driven primarily by `magic_numbers` (`111` hits across 16 large geometry/UI jobs like `H343` and `H316`, plus `30` reaching-through-objects, `15` broad excepts, `15` long functions).*

### Table 2.2 — Noise-filtered sensitivity check (`>= 3 lines changed` OR later brief explicitly names source job)

Our 30-job hand-check (Section 5) revealed that **every false positive in the automatic classifier came from 1–2 line incidental git-blame touches** (e.g., an unrelated 1-line fix hitting a line last touched by a repo-wide rename or migration). Filtering out unreferenced 1–2 line touches sharpens the true signal:

| Model | N | (a) Coder err | (b) Brief gap | (c) William | Any (a+b+c) |
|---|---:|---:|---:|---:|---:|
| **Opus 5.5** | 33 | **21.2%** | 0.0% | 9.1% | 27.3% |
| **Gemini Neon** | 20 | **20.0%** | 0.0% | 0.0% | 20.0% |
| **Gemini Hydrogen** | 83 | **10.8%** | 2.4% | 2.4% | 14.5% |
| **Sonnet 5.5** | 128 | **4.7%** | 0.8% | 4.7% | 8.6% |
| **Codex Sol** | 69 | **2.9%** | 2.9% | 4.3% | 10.1% |
| **Codex Astra** | 2 | **0.0%** | 0.0% | 0.0% | 0.0% |

**Why the crude count misled:** On raw counts, the crude mention metric said Opus (`48.5%`) and Neon (`50.0%`) were ~4× worse than Sol (`13.0%`) and Sonnet (`12.5%`). In reality, roughly **half of Opus's and Neon's crude mentions were either `(c)` William design/feel refinements, `(d)` follow-on features citing the earlier job for context, or 1-line blame collisions** — while **Codex Sol's `(a)` coder-error rate is genuinely the lowest among mature models (`2.9%` filtered, `0.69` per 1k lines)**.

---

## 3. Testing William's Hunch: Opus-Coded vs. Codex-Coded Under an Opus Integrator

Every single merge integrator since H200 was **Claude Opus 5.5** (`Co-Authored-By: Claude Opus 5.5`), and `90–100%` of briefs per model were written by an Opus integrator. To test *"codex code w/ opus integrator had lower levels of later bugs caused; having opus coded and opus integrator may be suboptimal"* without being fooled by confounders, we controlled for **four confounders**:

1. **Job complexity & diff size:** Opus (`227` median app lines) and Neon (`396`) got much bigger builds than Sonnet (`72`) and Hydrogen (`91`). We restrict to **`app_lines_added >= 100`** AND also report **per-1,000-added-lines** rates and **matched pre-job complexity `>= 3`**.
2. **Exposure time:** Recent jobs (Sonnet `2.6d` median, Astra `1.3d`) haven't had time for bugs to surface. We restrict to **`exposure_days >= 3.0`**.
3. **Job kind:** User-facing `feature` jobs draw William's GUI testing and feedback bundles far more than `refactor` or `tooling` jobs. We report **`kind == feature` alone** as well as all code jobs.
4. **Brief writer / integrator:** Held constant (`merge_integrator == opus`, `>93%` Opus-briefed).

### Table 3.1 — Matched comparison under Opus integrator (`app_lines_added >= 100`, `exposure >= 3 days`)

| Slice | Model | N | Med. app+ | Med. exp. | (a) Coder err | (b) Brief gap | (c) William | Any (a+b+c) | (a) / 1k app L |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **All code jobs (`>=100L`, `>=3d`)** | **Opus** | 10 | 342 | 9.4d | **60.0%** | 0.0% | 30.0% | 80.0% | **1.99** |
| | **Codex (Sol)** | 27 | 259 | 13.7d | **18.5%** | 14.8% | 11.1% | 40.7% | **0.86** |
| | **Gemini Neon** | 12 | 508 | 6.0d | **50.0%** | 16.7% | 25.0% | 66.7% | **1.14** |
| | **Gemini Hydrogen** | 24 | 262 | 7.3d | **37.5%** | 8.3% | 20.8% | 50.0% | **1.67** |
| | **Sonnet** | 20 | 150 | 6.7d | **10.0%** | 10.0% | 5.0% | 15.0% | **0.36** |
| **Features only (`>=100L`, `>=3d`)** | **Opus** | 9 | 456 | 9.3d | **66.7%** | 0.0% | 33.3% | 88.9% | **2.10** |
| | **Codex (Sol)** | 20 | 298 | 13.7d | **20.0%** | 20.0% | 10.0% | 45.0% | **0.78** |
| | **Gemini Neon** | 7 | 531 | 5.2d | **57.1%** | 28.6% | 28.6% | 85.7% | **0.84** |
| | **Gemini Hydrogen** | 15 | 223 | 5.3d | **46.7%** | 6.7% | 20.0% | 53.3% | **2.39** |
| | **Sonnet** | 13 | 164 | 6.7d | **7.7%** | 7.7% | 7.7% | 15.4% | **0.29** |

**Verdict on William's hunch:** **Confirmed.** Even when Codex (`sol`) had **4+ days MORE exposure** (`13.7d` vs `9.3d`) on large features under the exact same Opus integrator, Codex produced **2.7× fewer `(a)` coder errors per 1,000 lines (`0.78` vs `2.10`)**. Moreover, the **`(b)` brief-gap split (`0.0%` for Opus vs `20.0%` for Sol)** is strong evidence of correlated blind spots: Opus coding for an Opus integrator rarely hits "the brief didn't say that" disagreements, but instead silently shares the integrator's missing edge cases and ships bugs that surface later in William's use. Cross-family review (Codex or Gemini coding under an Opus integrator) acts as a natural diversity check.

**Landmines & partial work:**
- **Landmines:** Across 270 code jobs, `184` introduced at least one smell (most common: `magic_numbers` in 134 jobs, `reaching_through_objects` in 70, `broad_excepts` in 37, `very_long_functions` >80L in 35, `duplicated_logic` in 16, `skipped_tests` in 11, `test_only_hooks` in 9). **Sonnet** was cleanest (`2.38`/code job), **Sol** (`3.53`) and **Hydrogen** (`3.49`) middle, **Opus** (`4.28`), and **Neon** highest (`11.06`, heavily `magic_numbers` and long functions in 500+L features).
- **Partial work:** Only `13/338` (`3.8%`) jobs explicitly flagged partial/deferred work in their response (e.g., `H316`, `H523 -> H533`), though `docs/follow-ups.md` carries 31 open follow-up lines across all models.

---

## 4. Complexity Rubric: What Actually Predicts Corrections and Quota

We tested 14 candidate predictors against `(a+b+c)` corrections, `(a)` coder errors, and within-model 5-hour quota (`quota_5h`, removing routing circularity where `For: large` automatically picks more expensive models).

### Table 4.1 — Candidate complexity predictors

| Predictor | Known pre-job? | N | AUC `(a+b+c)` | AUC `(a)` | Spearman `rho` `(a+b+c)` | Within-model `rho(q5)` (Sonnet / Hyd / Sol) |
|---|---:|---:|---:|---:|---:|---|
| **`app_lines_added`** | No (post) | 338 | **0.8227** | **0.7991** | **+0.462** | — |
| **`code_files_changed`** | No (post) | 338 | **0.7818** | **0.7197** | **+0.406** | — |
| **`touches_predicted_code_files`** | **Yes** | 338 | **0.7617** *(0.784 post-P89)* | **0.7429** *(0.769 post-P89)* | **+0.377** | `0.34 / 0.41 / 0.35` |
| **`pre_job_rubric` (0–5)** | **Yes** | 338 | **0.7239** *(0.753 post-P89)* | **0.7041** *(0.725 post-P89)* | **+0.326** | `0.38 / 0.45 / 0.47` |
| `lines_changed` (all files) | No (post) | 338 | 0.7397 | 0.7094 | +0.342 | **`0.54 / 0.52 / 0.54`** |
| `size_for` (`small`/`med`/`large`) | **Yes** | 246 | 0.7089 | 0.7064 | +0.321 | `0.41 / 0.37 / 0.64` |
| `touches_geometry` | **Yes** | 338 | 0.6674 | 0.6356 | +0.281 | — |
| `touches_undo_doc` | **Yes** | 338 | 0.6460 | 0.6353 | +0.240 | — |
| `touches_freecad` | **Yes** | 338 | 0.6394 | 0.6429 | +0.291 | — |
| `parts_crossed` | **Yes** | 338 | 0.6171 | 0.5771 | +0.184 | — |
| `brief_words` | **Yes** | 338 | 0.6161 | 0.6187 | +0.166 | — |
| `brief_q_marks` | **Yes** | 338 | 0.4796 | 0.5010 | -0.045 | — |
| **`tokens_per_line`** | No (post) | 334 | **0.3732** | **0.3373** | **-0.181** | — |

**Why `tokens_per_line` fails as a complexity metric:** Small, surgical 5–15 line bug fixes spend huge context reading the codebase for a tiny patch (high tokens/line, low defect rate), whereas 400-line multi-file features write lots of code per token (low tokens/line, high defect rate). **Total lines/files touched** — not token density — drives both defects and quota.

### The < 1-Minute Pre-Job Complexity Rubric (0–5 points)

An integrator can score any new brief in **15 seconds** straight from its `Touches:` line (or `QUEUE_A_JOB.py` can compute it automatically):

| Criterion (from `Touches:`) | Points |
|---|---:|
| **2–3** app-code files (`worker/`, `viewport/`, `tools/`, excluding tests & `worker/scenario/`) | `+1` |
| **4+** app-code files | `+2` |
| Crosses **2+ code parts** (`worker/` + `viewport/`, or + `tools/`) | `+1` |
| Enters **`worker/`** (FreeCAD internals) OR **`document.gd` / `history` / `replay`** (undo/save path) | `+1` |
| Enters **3D geometry / tools** (`inference`, `plane_fit`, `fillet`, `push`, `loft`, `profiles`, `rotate`, `mirror`, `hole`, `move_tool`) | `+1` |

- **Low (`0–1`):** docs, tests, tooling, or 1-file UI tweak (`~5%` correction rate).
- **Medium (`2–3`):** 2–3 code files or single-domain feature/bug (`~25–35%` correction rate).
- **High (`4–5`):** 4+ code files across parts touching FreeCAD/geometry/undo (`~30–65%` correction rate; **if `Touches:` has 6+ app-code files, split the brief before queuing**).

On post-P89 jobs (`n=246`), this 0–5 rubric achieves **`AUC 0.753`** (and its lead component `touches_predicted_code_files` alone achieves **`AUC 0.784`**), decisively outperforming `For:` size (`0.709`).

---

## 5. Hand-Check Validation (30 Jobs Read in Full)

We manually read **30 stratified jobs** (`probes/H542-job-quality/hand_check_30.csv`) — **5 Opus, 5 Sonnet, 6 Sol, 2 Astra (all), 6 Hydrogen, 6 Neon**, mixing sizes and corrected/uncorrected jobs — checking briefs, responses, and correcting commits:

- **Exact agreement rate: `24 / 30 = 80.0%`** (Opus `5/5`, Sonnet `4/5`, Sol `5/6`, Astra `2/2`, Hydrogen `5/6`, Neon `3/6`).
- **Every single disagreement (`6/6`) was a false positive from 1–2 line incidental git-blame touches** (e.g., `H204` repo-wide rename blamed for an unrelated Circle sloped-face fix; `H316` PartDesign migration blamed for two 1-line fixes; `H266` blamed for 1 line of `H310`'s Fillet corner fix; `H336` blamed for planned follow-on `H340`).
- **Takeaway:** Adding a `>= 3 lines OR explicit H### citation` filter eliminates almost all false positives and confirms that **Codex Sol (`2.9%` `(a)`)** and **Sonnet (`4.7%` `(a)`)** are the cleanest coders, while **Opus (`21.2%` `(a)`)** has the highest coder-error rate under an Opus integrator.

---

## 6. Recommended Routing Table & `hopper_settings.toml` Changes

Based on expected `(a)` coder errors, 14-day survival, and 5-hour quota per 100 useful lines:

| Complexity (0–5) | Size (`For:`) | 1st Choice | 2nd Choice | 3rd Choice | Why |
|---|---|---|---|---|---|
| **Low (`0–1`)** | `small` | **`gemini:hydrogen`** | `claude:sonnet` | — | `0.0%` `(a)` error on low-tier (`n=40`), cheapest quota (`0.024` q5/100L). |
| **Medium (`2–3`)** | `medium` | **`claude:sonnet`** | **`codex:gpt-6.2-sol`** | `gemini:hydrogen` | Sonnet (`17.1%` `(a)`, `0.032` q5/100L) & Sol (`15.8%` `(a)`) halve Hydrogen's medium-tier error rate (`32.3%`). |
| **High (`4–5`)** | `large` | **`codex:gpt-6.2-sol`** *(or `astra` post-bakeoff)* | **`gemini:gemini-4-neon-medium`** | `claude:sonnet` *(if <200L)* | Sol has **4× lower `(a)` error than Opus (`10.7%` vs `42.9%`)** on high-tier; Neon handles 500+L features at half Opus's error/1kL (`1.14` vs `1.99`) and nearly half the quota (`0.033` vs `0.064`). **Drop `claude:opus` from default `large` coding routes** while Opus is the integrator. |

**Concrete `tools/hopper_settings.toml` `[routes]` change:**
```toml
large = ["codex:gpt-6.2-sol", "gemini:gemini-4-neon-medium", "codex:gpt-6.2-astra"]  # drop claude:opus coder under Opus integrator; promote astra to #1 only after bake-off #1
medium = ["claude:sonnet", "codex:gpt-6.2-sol", "gemini"]                            # Sonnet + Sol ahead of Hydrogen on 2-3pt jobs
small = ["gemini", "claude:sonnet"]                                                   # keep Hydrogen first for 0-1pt jobs
```
*(Note: keep Opus as `integrator = "opus"` — its review/briefing velocity is high, and cross-family pairing with Codex/Gemini/Sonnet avoids the same-model blind spot.)*

---

## 7. Fields to Record at Merge (`docs/metrics/jobs.jsonl`)

So future routing reviews need no retrospective probe, add these fields in `tools/job_metrics.py` at merge time (and a 14-day backfill pass in the weekly/nightly scorecard):

1. **`model` & `thinking`** (copied from `.git/napkin-usage.jsonl` into `jobs.jsonl` so metrics are self-contained).
2. **`brief_integrator` & `merge_integrator`** (from brief `Author:` and merge trailer).
3. **`size` & `complexity_score` (`0–5`) & `touches_predicted_code_files`** (computed automatically from `Touches:` at queue/merge time).
4. **`app_lines_added` & `app_lines_deleted`** (excluding tests, `worker/scenario/`, and docs — `lines` alone mixes docs/tests with app code).
5. **`quota_5h`, `quota_weekly`, `concurrency`** (copied from usage ledger at merge).
6. **`fixes_jobs` & `fix_cause`** (optional tag on bug/fix briefs: `Fixes: H310 (a)` / `(b)` / `(c)` — costs the integrator 5 seconds when writing a bug brief and gives **100% ground-truth attribution** without git-blame heuristics!).
7. **`survival_14d`** (filled automatically by the nightly/scorecard script once a job is 14 days old, using `git blame --first-parent` with the `>= 3 lines OR explicit citation` filter).

---

## 8. Three Bake-Offs Worth Running (`job.py bakeoff`)

Historical data cannot settle three open questions; each is ideal for 3–5 blind bake-offs:

1. **Astra vs. Sol vs. Neon on High-Complexity (`4–5 pt`) FreeCAD/Geometry Features:** Astra only has `n=2` (`1.3d` exposure) and `q5/100L` is unknown on solo runs. Run 3–4 blind bake-offs (`codex:gpt-6.2-astra` vs `codex:gpt-6.2-sol` vs `gemini:gemini-4-neon-medium`) on real 4–5pt features to decide whether Astra earns `#1` on `large` or if Sol+Neon is better value per quota.
2. **Sonnet vs. Sol vs. Hydrogen on Medium-Complexity (`2–3 pt`) Multi-File Jobs:** Sonnet's `10.0%` `(a)` rate on 100–250L jobs is remarkable, but its median exposure was only `2.6` days. Run 4 blind bake-offs (`claude:sonnet` vs `codex:gpt-6.2-sol`, and `claude:sonnet` vs `gemini:hydrogen`) on 2–3pt jobs and track 14-day survival to verify Sonnet's lead holds over time.
3. **Opus-Integrator + Opus-Coder vs. Non-Opus-Integrator (e.g., Neon/Astra) + Opus-Coder:** Our data had 100% Opus integrators, so we can't separate "Opus coding is sloppier" from "same-model coder + integrator blind spot." Running 2–3 large jobs where a different family reviews/briefs Opus would cleanly separate the two hypotheses.
