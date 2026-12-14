# T369: William's Bug-Hunting Time as Part of a Job's Cost

**References:** William (2026-12-13) on H561: *"I also can't help but think that, like, wasting my time with bug hunting has got to count for something."* Builds on H561 ([`T368-cost-per-lasting-job.md`](T368-cost-per-lasting-job.md)), H550/H552/H553 ([`probes/H550-correction-causes/`](../../probes/H550-correction-causes/feedback_items.csv)), and H559 (`Origin:` tracking).
**Probe:** [`probes/H562-william-time/`](../../probes/H562-william-time/README.md) (pure Python stdlib, rerunnable in ~1 s, read-only on `~/Documents/Napkin/Feedback/`).

---

## Short Answer

1. **William-minutes per job by model (`n = 322` H561 primary cohort, mid `[low–high]`):**
   - **Sol:** **`0.057`** min/job `[0.051–0.126]` (`0.26` min / 1k app lines)
   - **Hydrogen:** **`0.078`** min/job `[0.042–0.122]` (`0.51` min / 1k lines)
   - **Sonnet:** **`0.087`** min/job `[0.072–0.199]` (`0.79` min / 1k lines)
   - **Neon:** **`0.188`** min/job `[0.111–0.398]` (`0.47` min / 1k lines)
   - **Opus:** **`0.653`** min/job `[0.469–1.135]` (`3.26` min / 1k lines)
   - **Astra (`n = 2`):** **`0.000`** min/job
2. **Does William's time flip the overall ranking?**
   - **Sol vs. Hydrogen / Sonnet: No, not at realistic `$1–$2/min` rates.** Overall, Sol saves only `0.021` min/job over Hydrogen (`0.057` vs `0.078`) and `0.030` min/job over Sonnet (`0.057` vs `0.087`), while costing `+2.06%` to `+2.32%` more weekly quota — so Sol only beats Sonnet above **`r = 78.6%` wk/min** (`~$36/min`) and Hydrogen above **`r = 97.9%` wk/min** (`~$45/min`).
   - **Sol vs. Opus: Yes, at `r > 2.24%` wk/min (`~$1.03/min` at `$200/mo`).** Because Opus had the highest William-time (`0.653` min/job across `H285`, `H310`, `H414`), Sol passes Opus between `$1/min` (`3.03%` vs `3.07%`) and `$2/min` (`3.19%` vs `4.44%`).
   - **In Touches tier `4–5 (large)` (`n = 69`), Sol's low bug-hunting time matters much more:** Sol (`0.048` min/job) beats **Opus** (`1.236` min/job) once **`r > 0.885%` wk/min (`~$0.41/min`)**, and beats **Sonnet** (`0.622` min/job) once **`r > 3.935%` wk/min (`~$1.82/min`)**! Hydrogen (`0.000` min/job in `4–5`) beats Opus at `r > 0.019%` wk/min (`~$0.01/min`) and Sonnet at `r > 1.978%` wk/min (`~$0.91/min`).

---

## 1. Estimating William's Minutes per Item

### Method & Bounds
We measure both channels where William spends time hunting or reporting `coder`, `brief`, and `not_thought_through` bugs:

1. **Feedback bundles (`~/Documents/Napkin/Feedback/`, 80 bundles total):**
   - `dialog_s = abs(input.json["opened_ms"]) / 1000.0`: exact seconds the feedback dialog was open (writing `note.txt` and optionally marking up `markup.png`). Across all 80 bundles, median `dialog_s` = **`25.1 s`** (mean `31.8 s`).
   - `pre_input_s = (opened_ms - min(t_ms)) / 1000.0`: active mouse/key input span in `input.json`'s 60-second rolling buffer before opening the dialog.
   - `gap_s`: wall-clock seconds since the previous bundle in the same app session (`gap_s <= 1800 s`; 74 of 80 bundles are within-session). Median within-session `gap_s` = **`74.0 s`** (`1.23 min`); median discovery time `gap_s - dialog_s` = **`41.1 s`**.
   - **Bounds:**
     - **Low:** `min(gap_s, dialog_s + pre_input_s)` for within-session bundles (or `dialog_s + pre_input_s` for session-first) — strictly the directly logged active seconds in `input.json`.
     - **Mid:** `gap_s` for within-session bundles with `gap_s <= 300 s`; for session-first bundles or `gap_s > 300 s` (e.g. waiting 13.5 min for browser), `dialog_s + max(pre_input_s, 41.1 s)`.
     - **High:** `max(gap_s * 1.25, dialog_s + pre_input_s + 30 s)` within-session (`min(gap_s, 300 s)` for `> 300 s` gaps; `dialog_s + max(pre_input_s, 180 s)` for session-first).

2. **Integrator chat transcripts (`~/.claude/projects/-Users-Will-Sites-comitatus*/`):**
   - 5 hand-audited bug-reporting / clarification threads (`chat_01`–`chat_05`) where William reported a post-H200 bug directly in chat or clarified a feedback item (`H310` fillet bug + screenshot, `H317` outside cut, `H310` `T320`/`T321` digest follow-up, `H302` guide-on-Z, `H483` leftover windows), plus 2 `decision_log` items (`dl_01` `T245`, `dl_05` `I96`).
   - Multi-turn threads use exact transcript span (`ts_end - ts_start`); single-turn reports use `1.0–1.5 min` mid (`[0.5–2.0]` or `[0.5–3.0]`).

### 10 Hand-Checked Items ([`hand_check_10.csv`](../../probes/H562-william-time/hand_check_10.csv))

| ID | Channel / Ref | Origin Job | `dialog_s` | `pre_input_s` | `gap_s` | Rej. | Low / **Mid** / High (min) | Note / Summary |
|---|---|---|---:|---:|---:|---:|---|---|
| `fb_05` | `2026-12-08 204957` | `H302` | `23.7` | `49.7` | `74.0` | 1 | `1.22` / **`1.23`** / `1.72` | Parallel guide line trouble |
| `fb_17` | `2026-12-08 211033` | `H366` | `44.5` | `59.8` | `122.0` | 1 | `1.74` / **`2.03`** / `2.54` | Fillet circle + Cmd+Shift+F in menu |
| `fb_21` | `2026-12-08 211543` | `H310` | `113.5` | `60.0` | `140.0` | 1 | `2.33` / **`2.33`** / `3.39` | Roundover edge lines disappear close-in (471 chars) |
| `fb_26` | `2026-12-10 223417` | `H398` | `20.2` | `5.3` | `182.0` | 0 | `0.43` / **`3.03`** / `3.79` | Missing grid line in imperial grid (`markup.png`) |
| `fb_40` | `2026-12-11 173325` | `H430` | `11.0` | `23.6` | *(1st)* | 0 | `0.58` / **`0.87`** / `3.18` | Text overlap in properties (`markup.png`) |
| `fb_44` | `2026-12-11 174812` | `H414` | `34.2` | `18.6` | `476.0` | 9 | `0.88` / **`1.25`** / `5.00` | Screw amber wave not projecting |
| `fb_59` | `2026-12-12 135842` | `H507` | `44.0` | `20.9` | *(1st)* | 0 | `1.08` / **`1.42`** / `3.73` | 3D print bed center + busy indicator |
| `fb_77` | `2026-12-12 143715` | `H508` | `21.6` | `3.2` | `807.0` | 1 | `0.41` / **`1.05`** / `5.00` | Browser 3D load lag update |
| `chat_01` | `8601449a 03:00:34` | `H310` | — | — | — | — | `2.00` / **`4.43`** / `6.00` | Fillet bug on `600×300×311` box + screenshot |
| `chat_04` | `132c087c 21:24:10` | `H302` | — | — | — | — | `2.00` / **`3.57`** / `5.00` | Guide going on Z instead of Y (3 turns) |

---

## 2. Charging Time to Origin Jobs

- **Included (`38` post-H200 items, `55.2` min mid `[38.2–102.0]`):** `31` `not_thought_through` feedback bundles (23 primary + 8 duplicates), `2` `not_thought_through` decision-log items (`dl_01`, `dl_05`), and `5` chat bug threads (`chat_01`–`chat_05`) matching `coder`, `brief`, or `not_thought_through`.
- **Excluded:** `real_design_change` (`18`), `new_idea` (`10`), `not_a_change` / praise (`10`), `unclear` / external (`1`), `pre-H200` items (`18`), and agent/test-caught `pairs.csv` items where William spent 0 bug-hunting time.
- **`Origin:` lines since H559:** `0` jobs in `docs/metrics/jobs.jsonl` have `origins` populated yet (`H559` just merged).
- **Sensitivity note (`H302`):** `H302` (Codex, `model=None` in `jobs.jsonl`, no H554 NNLS quota) has `5` items totaling **`9.95` min** (`fb_05`, `fb_06`, `fb_64`, `dl_01`, `chat_04`). Because `H302` is outside H561's `n = 322` primary cohort, those `9.95` min are excluded from the primary table (if attributed to Codex/Sol, Sol's overall rate would rise from `0.057` to `0.201` min/job, still well below Opus's `0.653` min/job).

---

## 3. William-Minutes per Model & Touches Tier (`n = 322` Primary Cohort)

| Model | Jobs (`n`) | App lines | Lasting quota (wk %) | Items | **Min / job** `[Low–High]` | **Min / 1k app L** |
|---|---:|---:|---:|---:|---:|---:|
| **Sol** | 68 | 15,223 | `2.946%` | 4 | **`0.057`** `[0.051–0.126]` | **`0.26`** |
| **Hydrogen** | 81 | 12,303 | `0.884%` | 4 | **`0.078`** `[0.042–0.122]` | **`0.51`** |
| **Sonnet** | 120 | 13,133 | `0.629%` | 8 | **`0.087`** `[0.072–0.199]` | **`0.79`** |
| **Neon** | 20 | 8,059 | `4.305%` | 4 | **`0.188`** `[0.111–0.398]` | **`0.47`** |
| **Opus** | 32 | 6,417 | `1.610%` | 13 | **`0.653`** `[0.469–1.135]` | **`3.26`** |
| **Astra** | 2 | 204 | `13.966%` | 0 | **`0.000`** `[0.000–0.000]` | **`0.00`** |

### By Touches Tier × Model

| Touches Tier | Model | `n` | Lasting quota (wk %) | Items | **Min / job** | **Min / 1k app L** |
|---|---|---:|---:|---:|---:|---:|
| **0–1 (`small`)** | Sonnet | 74 | `0.520%` | 0 | `0.000` | `0.00` |
| | Hydrogen | 50 | `0.621%` | 2 | `0.079` | `0.69` |
| | Opus | 9 | `0.845%` | 0 | `0.000` | `0.00` |
| | Neon | 5 | `1.385%` | 1 | `0.200` | `1.95` |
| | Sol | 27 | `2.486%` | 0 | `0.000` | `0.00` |
| **2–3 (`medium`)** | Sonnet | 34 | `0.666%` | 3 | `0.086` | `0.47` |
| | Hydrogen | 24 | `0.982%` | 2 | `0.100` | `0.46` |
| | Neon | 3 | `1.251%` | 0 | `0.000` | `0.00` |
| | Opus | 10 | `1.266%` | 4 | `0.483` | `2.29` |
| | Sol | 17 | `2.957%` | 3 | `0.161` | `0.55` |
| **4–5 (`large`)** | Sonnet | 12 | `1.196%` | 5 | **`0.622`** | `3.14` |
| | Opus | 13 | `2.404%` | 9 | **`1.236`** | `3.75` |
| | Hydrogen | 7 | `2.427%` | 0 | **`0.000`** | `0.00` |
| | Sol | 24 | `3.456%` | 1 | **`0.048`** | `0.18` |
| | Neon | 12 | `6.285%` | 3 | `0.229` | `0.37` |

---

## 4. The Exchange Rate `r` & Model Ranking Flips

Total cost = `lasting_quota_% + william_minutes × r`, where `r` is the weekly-quota `%` one of William's minutes is worth.

### Assumed Plan Prices
- **Uniform `$200/mo` baseline** (Claude Max 20x `$200/mo`, ChatGPT Pro `$200/mo`, Gemini `$200/mo`): at `4.333 weeks/month`, `100%` of a week = `$46.15`, so `1%` of a week = **`$0.4615`**. Thus **`$1/min` = `2.167% wk/min`** and **`$2/min` = `4.333% wk/min`**.
- **Tiered `$200/$250/mo` sensitivity** (Google AI Ultra `$250/mo` → `1%` wk = `$0.5769`, `$1/min` = `1.733% wk/min`, `$2/min` = `3.467% wk/min`): produces the **exact same model rankings** at `$0`, `$1`, and `$2/min`.

### Overall Rankings at `$0`, `$1`, and `$2` per Minute

| Rate | #1 | #2 | #3 | #4 | #5 | #6 |
|---|---|---|---|---|---|---|
| **`$0/min`** (`r = 0`) | **Sonnet** (`0.63%`) | **Hydrogen** (`0.88%`) | **Opus** (`1.61%`) | **Sol** (`2.95%`) | **Neon** (`4.30%`) | **Astra** (`13.97%`) |
| **`$1/min`** (`r = 2.17%`) | **Sonnet** (`0.82%`) | **Hydrogen** (`1.05%`) | **Opus** (`3.03%`) | **Sol** (`3.07%`) | **Neon** (`4.71%`) | **Astra** (`13.97%`) |
| **`$2/min`** (`r = 4.33%`) | **Sonnet** (`1.00%`) | **Hydrogen** (`1.22%`) | **Sol** (`3.19%`) | **Opus** (`4.44%`) | **Neon** (`5.12%`) | **Astra** (`13.97%`) |

### Pairwise Crossover `r*` (Overall & `4–5 Large`)
- **Sonnet vs. Opus / Neon:** Sonnet dominates overall (lower quota AND fewer minutes).
- **Hydrogen vs. Opus / Neon:** Hydrogen dominates overall (lower quota AND fewer minutes).
- **Sol vs. Neon:** Sol dominates overall (lower quota AND fewer minutes).
- **Sol vs. Opus:** Sol beats Opus when **`r > 2.24% wk/min`** (`~$1.03/min` overall) — and in **`4–5 (large)`** when **`r > 0.89% wk/min`** (`~$0.41/min`).
- **Sol vs. Sonnet:** Sol beats Sonnet overall only when **`r > 78.56% wk/min`** (`~$36/min`), **but in `4–5 (large)`** Sol beats Sonnet when **`r > 3.94% wk/min`** (`~$1.82/min`).
- **Sol vs. Hydrogen:** Sol beats Hydrogen overall only when **`r > 97.87% wk/min`** (`~$45/min`); in `4–5 (large)`, Hydrogen has `0.000` min and dominates Sol.
- **Hydrogen vs. Sonnet:** Hydrogen beats Sonnet overall when **`r > 30.25% wk/min`** (`~$14/min`), and in `4–5 (large)` when **`r > 1.98% wk/min`** (`~$0.91/min`).
- **Neon vs. Opus:** Neon beats Opus overall when **`r > 5.79% wk/min`** (`~$2.67/min`), and in `4–5 (large)` when **`r > 3.86% wk/min`** (`~$1.78/min`).

---

## 5. What to Record From Now On (Proposal, Not Built)

To eliminate future probes, carry William's minutes automatically along the same pipeline H559 built for `origins`:
1. **At bundle save (`viewport/feedback.gd`):** Record `prev_bundle_gap_s` (seconds since the previous bundle saved in the same session, or `null` if session-first) and `active_input_s` (`(open_ms - min_t_ms) / 1000.0`) inside `input.json` alongside `opened_ms`.
2. **At digest / brief creation (`tools/READ_WILLIAMS_FEEDBACK.py` + `tools/job.py`):** Compute `william_minutes` from the bundle (`prev_bundle_gap_s` if `<= 300 s`, else `dialog_s + max(active_input_s, 41 s)`) or chat thread, and include a `William-minutes: <m>` header line in the bug job's handoff brief beside `Origin:`.
3. **At merge (`tools/integrate.py` + `tools/job_metrics.py`):** Parse `William-minutes:` in `integrate.py` and store `william_minutes` on `merge_row` in `docs/metrics/jobs.jsonl` beside `origins` (defaulting to `0.0` for test-caught fixes). `job_metrics.py card` can then report `total_cost(r) = quota_weekly + william_minutes * r` directly.
