# T358: Pre-Job Token-Burn Proxy & Bug-vs-Feature Cost/Risk Analysis

**References:** William (2026-12-13): *"find a reliable proxy for token burn on the different job size classes"* and *"if something is complex enough to cause a bug the fix may also be."* Follows up H542 ([job-quality-probe.md](job-quality-probe.md)) and uses H550's re-read correction causes ([T359-correction-causes.md](T359-correction-causes.md)).
**Probe:** [`probes/H549-token-burn-proxy/`](../../probes/H549-token-burn-proxy/README.md) (pure Python stdlib, rerunnable end-to-end in ~80 s).

## Short Answer

1. **Is there a reliable pre-job proxy for exact token burn?** **No.** Even the best pre-job proxy (`log1p(touches_total_files) + h542_rubric`, plus model) explains **35.3%** of the variance in `log10(tokens)` on the newest-20% chronological holdout (median error **1.64x**), and `For: large` median burn drifted **2.4x downward** in the newest 20% of jobs (`15.5M -> 6.3M`), breaking level-calibrated `R²` within `large`. About **60–65% of token burn variance is execution-time variance** (review returns, multi-session debug loops, FreeCAD quirks) that no brief feature can foresee.
2. **Is there a reliable pre-job *ranker*?** **Yes.** `log1p(touches_total_files) + h542_rubric` holds cleanly on the newest-20% holdout (`Spearman rho = +0.604` without model, `+0.594` with model; `holdout R² = +0.352` / `+0.353`) and preserves rank order inside every `For:` size class (`small` `+0.62`, `medium` `+0.45`, `large` `+0.60`), beating `For:` alone (`rho = +0.46`).
3. **Should it replace `For:` in routing?** **No — sit beside `For:` as a pre-queue check/flag.** File counts miss probes/investigations (`0` app-code files, high burn) and over-score mechanical multi-file edits (`5–13` files, 15 turns). Use the formula to flag `For:` mismatches before queuing; keep `tools/hopper_settings.toml` unchanged unless William decides otherwise.
4. **Are bug fixes cheaper or safer than features at matched `Touches:` size?** **No.** Controlling for `Touches:` size and model, bug fixes burn **0.90x** as many tokens as features (**1.13x** at 2–3 code files) and carry the **same coder+brief fault density per 1,000 app lines added** (`0.37` vs `0.36/1kL`, and higher `coder+brief+william` density `1.47` vs `0.90/1kL`). They only look safer *per job* (`0.023` vs `0.102`) because their diffs are 4.5x smaller. William's hunch is confirmed.

---

## 1. Cost, Measured Properly (Token Audit)

We joined all **505** merged jobs in `docs/metrics/jobs.jsonl` against `.git/napkin-usage.jsonl`, `.git/napkin-job-attempts.jsonl`, `tests/reading_cost.json`, and local Claude/Codex/Gemini transcripts, summing all attempts and resumes of each job and never backfilling missing counts with quota percent.

Two accounting bugs in existing logs had to be avoided:
- **Claude in `.git/napkin-usage.jsonl`:** records only the *last turn's* context/output (e.g., H546 logs `104,740 in / 476 out`, whereas summing its 22 API requests in the transcript gives `2,008,282` total tokens: `50` raw in + `78,765` cache create + `1,920,688` cache read + `8,779` out). We parse Claude transcripts directly and drop any Claude job missing a transcript.
- **Codex in `tests/reading_cost.json`:** `tools/reading_cost.py` alternates between `token_usage_record` (thread total) and `event_msg/token_count` (turn total); whenever the latter is smaller than the former, `total < previous` triggers a false counter reset and re-adds the entire cumulative total (~50x overcount, e.g., `448M` vs actual `8.2M` on H522). We parse `event_msg/token_count` alone (with `.git/napkin-usage.jsonl` fallback for 20 older rotated rollouts, flagging `turns_usable=False` on those 20 since the ledger records user turns, not API turns).
- **Gemini:** `.git/napkin-usage.jsonl` matches transcript totals to the exact token (`input_tokens + cache_read_tokens + output_tokens`), and deduplicating old human-readable nicknames (e.g. `gemini-neon`) against resolved UUIDs recovers 19 older jobs cleanly.

| Agent | Merged jobs | Usable token counts | With API turns | Dropped (reason) |
|---|---:|---:|---:|---|
| `claude` | 189 | **180** (95.2%) | 180 | 9 (`no_session_linked`, older backfilled jobs) |
| `gemini` | 191 | **189** (99.0%) | 189 | 2 (`transcript_and_usage_missing`) |
| `codex` | 110 | **73** (66.4%) | 53 | 35 (`no_session_linked`), 1 (`partial_attempts_missing`), 1 (`missing`) |
| `gemini + claude` | 1 | **1** (100%) | 1 | — (H127, both sessions summed) |
| `unknown` | 14 | **0** (0%) | 0 | 14 (`no_session_linked`, pre-logging jobs) |
| **Total** | **505** | **443 (87.7%)** | **423** | **62 dropped (never filled with quota %)** |

**Usable jobs by model:** `hydrogen` 150, `sonnet` 126, `sol` 75, `opus` 45, `neon` 42, `astra` 4, `unknown` 1.

---

## 2. Candidate Pre-Job Proxies & Holdout Validation

All 443 usable jobs were split chronologically: **oldest 80% train** (`n = 354`, H054–H462) and **newest 20% held-back test** (`n = 89`, H464–H546). Target: `log10(tokens_total)`. Pre-job file lines and function counts were read at `<merge>^1` via `git cat-file --batch` (new files = 0) so there is zero leakage.

### Table 2.1 — Pooled fit across all 443 usable jobs (with and without model factor)

| Proxy (all known pre-job) | `+model` Train `R²` | `+model` Holdout `R²` | `+model` Holdout `rho` | `+model` Med err | No-model Holdout `R²` | No-model Holdout `rho` |
|---|---:|---:|---:|---:|---:|---:|
| Model only (baseline) | +0.157 | +0.073 | +0.207 | 1.75x | — | — |
| **`log1p(touches_total_files)`** | +0.323 | **+0.349** | +0.555 | **1.59x** | **+0.350** | **+0.592** |
| **`h542_rubric` (0–5)** | +0.336 | **+0.294** | +0.565 | 1.67x | +0.291 | +0.560 |
| `touches_code_files` | +0.304 | +0.293 | +0.534 | 1.63x | +0.302 | +0.579 |
| `folder_guides_lines` | +0.314 | +0.196 | +0.457 | 1.72x | +0.117 | +0.391 |
| `log1p(touches_functions)` | +0.180 | +0.194 | +0.423 | 1.63x | +0.114 | +0.391 |
| `log1p(touches_lines)` | +0.200 | +0.188 | +0.395 | 1.73x | +0.104 | +0.417 |
| `log1p(tests_covering_touches)` | +0.246 | +0.184 | +0.441 | 1.74x | +0.104 | +0.307 |
| `log1p(touches_file_dependents)` | +0.220 | +0.161 | +0.374 | 1.60x | +0.144 | +0.426 |
| `log1p(callers_of_touched_funcs)` | +0.158 | +0.076 | +0.202 | 1.74x | -0.003 | -0.037 |
| `names_reproducer` | +0.215 | +0.048 | +0.309 | 1.65x | -0.089 | +0.063 |
| `log1p(reading_path_words)` | +0.176 | +0.027 | +0.215 | 1.76x | +0.018 | +0.119 |
| `log1p(brief_words)` *(overfits!)* | +0.240 | **-0.104** | +0.276 | 1.70x | -0.187 | +0.209 |
| **Best clean 2: `log1p(touches_total_files) + h542_rubric`** | **+0.365** | **+0.353** | **+0.594** | **1.64x** | **+0.352** | **+0.604** |
| Naive train-best 2 (`brief_words + rubric`) | +0.388 | +0.199 | +0.483 | 1.57x | — | — |
| Clean 3 (`+ log1p(touches_lines)`) | +0.365 | +0.353 | +0.589 | 1.66x | +0.353 | +0.602 |

**Why the new reading/brief features didn't beat `Touches:`:**
- **`brief_words` overfits** (`+0.240 -> -0.104` on holdout): recent briefs got longer (worker feedback digests, structured reading paths) without burning proportionally more tokens.
- **`callers_of_touched_funcs`** (`dependency_map.py callers`) is sparse: only 30 of 443 usable briefs name specific functions in `Touches:` files. File-level dependents (`touches_file_dependents`) is denser and reaches holdout `rho = +0.426`, still below `touches_total_files`.
- **`touches_lines`, `touches_functions`, `folder_guides_lines`, and `tests_covering_touches`** all correlate positively (`holdout rho = +0.31` to `+0.43`), but once `log1p(touches_total_files)` and `h542_rubric` are in the model, adding them adds `+0.000` on holdout `R²`.
- **On post-P89 jobs (`n = 251`, where `For:` exists):** `log1p(touches_total_files)` alone beats `For:` size on holdout (`rho = +0.579` vs `+0.462`; `R² = +0.029` vs `-0.029`). Combining `For:` + `log1p(touches_total_files)` reaches `holdout rho = +0.604`, `holdout R² = +0.134`.

### Table 2.2 — Per `For:` size class (80/20 chronological holdout within each class)

| Size class | N (train / test) | Train median | Holdout median | Best stable proxy (no model) | Train `rho` | Holdout `rho` | Holdout `R²` (no model) |
|---|---:|---:|---:|---|---:|---:|---:|
| `small` | 98 (78 / 20) | 2.33M | 2.64M | `log1p(touches_total_files)` *(funcs `0.76`)* | +0.534 | **+0.619** | **+0.252** |
| `medium` | 97 (78 / 19) | 6.42M | 6.27M | `log1p(touches_total_files)` *(rubric `0.42`)* | +0.400 | **+0.445** | -0.101 |
| `large` | 56 (45 / 11) | **15.46M** | **6.33M** | `log1p(touches_total_files)` *(guides `0.76`)* | +0.409 | **+0.598** | **-3.856** *(level drift)* |

The negative `holdout R²` on `large` (`-3.86`) is a **regime shift**, not a failure of ranking: the newest 11 `For: large` jobs (H493–H542) burned a median of **6.33M** tokens vs **15.46M** in the earlier 45 (2.44x lower, matching `medium`). Any level-calibrated predictor trained on earlier `large` jobs systematically over-predicts recent `large` jobs, even though `touches_total_files` still ranks them accurately (`rho = +0.598`).

### Table 2.3 — Per model (80/20 chronological holdout within each model)

| Model | N (train / test) | Train med | Holdout med | Adjusted burn mult (vs Hydrogen) | Best single proxy | Train `R²` | Holdout `R²` | Holdout `rho` |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| `hydrogen` | 150 (120 / 30) | 2.75M | 3.50M | **1.00x** | `log1p(touches_total_files)` | +0.245 | **+0.425** | **+0.767** |
| `neon` | 42 (34 / 8) | 3.29M | 8.54M | **1.50x** | `h542_rubric` | +0.371 | +0.148 | **+0.693** |
| `sonnet` | 126 (101 / 25) | 4.17M | 3.20M | **1.55x** | `h542_rubric` | +0.180 | -0.343 | +0.375 |
| `opus` | 45 (36 / 9) | 4.68M | 6.33M | **1.83x** | `log1p(reading_path_words)` | +0.490 | +0.147 | **+0.676** |
| `sol` | 75 (60 / 15) | 7.94M | 8.59M | **2.54x** | `log1p(touches_total_files)` | +0.224 | +0.104 | +0.266 |

*(Astra has `n = 4` usable jobs — too small for a per-model fit.)* Model choice itself is a major cost lever: on the same brief (`log1p(touches_total_files)` + `h542_rubric` held constant), **Codex Sol burns 2.54x** as many total tokens as Gemini Hydrogen, Opus **1.83x**, Sonnet **1.55x**, and Neon **1.50x**.

---

## 3. William's Second Question: Bug Fixes vs. Features at Matched Size

### 3.1 Token cost by kind and matched `Touches:` size

Controlling for `log1p(touches_code_files)`, `log1p(touches_lines)`, and `model` across all 221 usable code-touching bug and feature jobs, **bug fixes burn 0.90x as many tokens as features** (essentially equal).

| `Touches:` code files | Bug fixes (n / med tokens) | Features (n / med tokens) | Bug / Feature ratio |
|---|---:|---:|---:|
| `1` code file | 12 / 3.16M | 35 / 3.41M | **0.93x** |
| `2–3` code files | 24 / 3.67M | 53 / 3.25M | **1.13x** |
| `4+` code files | 12 / 6.66M | 85 / 10.44M | **0.64x** |
| **All usable (unmatched)** | 50 / 4.10M (med 48 turns) | 192 / 5.60M (med 53 turns) | **0.73x** *(size-confounded)* |

*(Other kinds, unmatched medians: `refactor` 6.65M [n=35], `test_fix` 3.76M [n=19], `tooling` 3.26M [n=82], `docs` 2.51M [n=15], `investigation` 1.93M [n=50].)*

### 3.2 14-day corrections using H550's re-read causes (`pairs.csv`)

Denominator: H542's H200+ blame-measured code-job cohort (`app_lines_added > 0`). Computed directly from `probes/H550-correction-causes/pairs.csv` (not H542's `(a)/(b)/(c)` categories), counting a later fix to a bug fix's own lines within 14 days as a correction of the fix. Note: the 28 `inherited`/`nearby` faults in `pairs.csv` are not yet credited to their origin job (a later job, H552, will trace those and add `origin_job`/`origin_cause` columns; `analyze.py` reruns directly from `pairs.csv`).

| `Touches:` code files | Kind | Jobs | App lines added | `coder+brief` pairs | `coder+brief` / job | `coder+brief` / 1k L | `counted` (`c+b+w`) | `counted` / 1k L |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `1` file | bug | 9 | 212 | 0 | 0.000 | 0.00 | 0 | 0.00 |
| `1` file | feature | 16 | 3,627 | 2 | 0.125 | 0.55 | 4 | 1.10 |
| `2–3` files | bug | 22 | 1,554 | 1 | 0.045 | **0.64** | 3 | **1.93** |
| `2–3` files | feature | 32 | 5,154 | 2 | 0.063 | 0.39 | 9 | 1.75 |
| `4+` files | bug | 12 | 1,046 | 0 | 0.000 | 0.00 | 1 | **0.96** |
| `4+` files | feature | 68 | 24,522 | 8 | 0.118 | 0.32 | 17 | 0.69 |
| **All code jobs** | **bug** | **43** | **2,712** | **1** | **0.023** | **0.37** | **4** | **1.47** |
| **All code jobs** | **feature** | **118** | **33,504** | **12** | **0.102** | **0.36** | **30** | **0.90** |

The 4 counted corrections on bug fixes were: H397 -> H543 (`coder`: straight-edge fallback ran on every picked body instead of curved faces only), H398 -> H439 & H505 (2x `william`: grid snap/fade feel), and H439 -> H505 (`william`: fade reworked).

**Plain verdict:** Bug fixes are **not** cheaper than features once `Touches:` size is matched (`0.90x` overall, `1.13x` at 2–3 files), and they are **just as risky per line written** (`0.37` vs `0.36` coder+brief faults per 1k lines; `1.47` vs `0.90` counted per 1k lines; small counts so treat rates cautiously). Do not route a 2–3+ file bug fix down to a smaller model just because its `Kind:` is `bug`.

---

## 4. Hand Check: 15 Jobs the Best Proxy Got Most Wrong

Residuals from the clean pooled model (`log1p(touches_total_files) + h542_rubric + model`, all 443 usable jobs; full dossier in `probes/H549-token-burn-proxy/worst_15_dossier.txt`):

| # | Job | Model | Actual vs Pred | Ratio | Why the proxy missed |
|---:|---|---|---:|---:|---|
| 1 | H142 | neon | 39.9M vs 3.0M | **13.3x** | 1-file `tools/job.py` fix that spiraled into 2 sessions / 164 turns debugging parallel-take locking. |
| 2 | H317 | neon | 120.6M vs 9.5M | **12.7x** | Massive Draft-array -> `PartDesign::LinearPattern` rewrite (2,915 L / 28 files) returned once (2 sessions, 454 turns). |
| 3 | H245 | hydrogen | 16.0M vs 1.6M | **10.1x** | `Touches:` listed 1 new scenario file (`0` app-code files, rubric 0), but folding 5 test suites took 934 L and 2 attempts (135 turns). |
| 4 | H452 | sonnet | 31.5M vs 3.4M | **9.4x** | Measurement probe (`0` app-code files, rubric 0) that patched and debugged live Godot/FreeCAD frame+sync probes across 2 sessions (200 turns). |
| 5 | H432 | sonnet | 19.1M vs 2.4M | **7.8x** | `For: small` feedback digest (`docs/worker-feedback.md` only), but Sonnet spent 154 turns / 2 sessions auditing every referenced code path. |
| 6 | H270 | opus | 19.6M vs 2.9M | **6.8x** | FreeCAD placement trial (`Touches:` listed 1 proposal `.md`, rubric 0), while Opus ran 103 turns of FreeCAD probing. |
| 7 | H201 | hydrogen | 42.8M vs 6.5M | **6.6x** | Complex 3D face-fit geometry across 18 files (980 L) that was returned once and retaken (2 sessions). |
| 8 | H149 | sonnet | 0.74M vs 4.6M | **0.16x** | `Touches:` listed 7 files (3 code + docs/tests), but the actual change was a trivial 21-line clear helper done in 10 turns. |
| 9 | H431 | opus | 56.9M vs 9.7M | **5.9x** | U01 history-tree persistence across 13 files (884 L), returned once after review (2 sessions, 234 turns). |
| 10 | H338 | sonnet | 1.46M vs 7.6M | **0.19x** | `Touches:` listed 8 files including `main.gd` and `serve.py` (high rubric), but deduplicating `PROTOCOL_VERSION` was mechanical (16 turns). |
| 11 | H271 | hydrogen | 15.5M vs 3.0M | **5.1x** | 12-file night-test runner overhaul mostly in `.sh` scripts/docs, so `touches_code_files=1` (rubric 0) under-scored a 128-turn job. |
| 12 | H186 | hydrogen | 0.45M vs 2.3M | **0.20x** | Deleting two `.command` files and moving `sim/front_sim.py` -> `tools/front_sim.py` (5 paths, zero logic work, 16 turns). |
| 13 | H063 | opus | 1.85M vs 9.4M | **0.20x** | Measurement artifact: part of the sole shared 4-job Claude session (`H061–H064`), whose timestamp slice captured only 9 turns of a 936 L feature. |
| 14 | H126 | neon | 41.3M vs 8.3M | **5.0x** | Face ties on linked copies across 7 files; took 2 sessions / 171 turns to resolve FreeCAD copy-placement interactions. |
| 15 | H147 | hydrogen | 0.64M vs 3.1M | **0.21x** | `Touches:` listed 13 `tools/test_*.py` files (inflating file count), but it was a repetitive 55-line `-v` flag tweak across all 13 in 19 turns. |

**Takeaway from the 15 misses:** **8 of 10** worst over-burns had **2 sessions** (returns/resumes, 135–454 turns), **3 of 10** were probes/scenarios with `0` app-code files, and **4 of 5** worst under-burns were mechanical/repetitive edits across 5–13 files finished in 10–19 turns.

---

## 5. Scriptable Formula & Routing Recommendation

### Formula (computable from any brief before queuing)

Given a brief's `Touches:` file list:
- `n_files = len(touches_predicted)` (all files in `Touches:`)
- `rubric` = H542's 0–5 score (`+1` for 2–3 app-code files or `+2` for 4+; `+1` if >=2 code parts among `worker/`, `viewport/`, `tools/`; `+1` if `worker/` or `document.gd`/`history`/`replay`/`session.py`; `+1` if 3D geometry/tool module)

```python
import math

# Model-agnostic pre-job expected total tokens (holdout rho = +0.604, R^2 = +0.352)
log10_tokens_base = 6.2731 + 0.1235 * math.log1p(n_files) + 0.0836 * rubric
predicted_tokens = 10 ** log10_tokens_base

# Optional model-specific prediction (holdout rho = +0.594, R^2 = +0.353)
MODEL_OFFSET = {"hydrogen": 0.0, "neon": 0.1751, "sonnet": 0.1908, "opus": 0.2633, "sol": 0.4045}
log10_tokens_model = 6.0933 + 0.1506 * math.log1p(n_files) + 0.0671 * rubric + MODEL_OFFSET[model]
```

Reference points (`predicted_tokens`, model-agnostic):
- `1 file, rubric 0` -> **2.3M** (typical `small`)
- `3 files, rubric 2` -> **4.1M** (borderline `small`/`medium`)
- `6 files, rubric 3` -> **6.6M** (typical `medium`)
- `10 files, rubric 5` -> **10.7M** (typical `large`)

### Routing recommendation: sit beside `For:`, do not replace it

- **Keep `For:` as the routing authority** (`tools/hopper_settings.toml` untouched): `For:` captures things no static formula sees — FreeCAD probes (`0` code files, `large` burn), architectural difficulty, and mechanical 10-file renames (`small` burn).
- **Sit the formula beside `For:` in `QUEUE_A_JOB.py`** (or integrator review) as an advisory mismatch flag:
  - Warn if `For: small` has `predicted_tokens >= 5.0M` (`rubric >= 3` or `n_files >= 5`) — likely under-sized (including 2–3+ file bug fixes!).
  - Warn if `For: large` has `predicted_tokens < 3.5M` and `Kind:` is not `investigation`/`probe` — likely over-sized.
- **No change to `tools/hopper_settings.toml`** in this job; routing thresholds remain William's call.
