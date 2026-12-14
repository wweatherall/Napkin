### H561 — Probe: cost per lasting job per model, and coder × integrator pairs (T368)

Author: opus-integrator | Date: 2026-12-13 | Status: answered | For: large

Item: T368
Completes: T368
Kind: research
Brief effort: files_read=4 questions=0 revisions=0 full=false

References: William, 2026-12-13, passing on ChatGPT: "Measure total cost through correction. Sol might spend more
tokens initially but fewer overall once subsequent repairs are included ... optimize for cost per successfully
solved problem, not cost per completed job"; "Reanalyse the Gemini stretch. Build a coder–integrator matrix to see
which pairings produce the fewest errors." Builds on H542 (`probes/H542-job-quality/`), H550/H552/H553
(`probes/H550-correction-causes/`: pairs with coder/brief/william causes, origins traced), H554 (quota burn), and
uses H558's backfilled `jobs.jsonl` fields (`merge_integrator_model`, `brief_integrator_model`, `quota_5h`, `quota_weekly`, `app_lines_added`).

Touches: probes/H561-cost-per-lasting-job/ (new), docs/proposals/T368-cost-per-lasting-job.md

Request (no app or tools code; scripts in the probe folder, rerunnable):
1. Per job since H200: its own quota (5-hour %, weekly %, each agent's own scale; say how you compare across
   agents, e.g. share of that agent's weekly budget and, where known, tokens), plus the quota of every later job
   that corrected it with cause `coder` or `brief` (H550's pairs and origins; a correcting job that fixed several
   jobs splits its cost by lines). Not `design`.
2. Per model and per Touches score tier: cost per lasting job = (own + correction cost) / jobs, beside the plain cost
   per job; and which ranking changes. Say plainly whether Sol's higher first cost is paid back.
3. A coder × integrator matrix (by model, the brief writer and the merger separately) of corrections per job and per
   1,000 app lines, with n in each cell. H558 found every merge since H200 was made by Opus (claude-opus-5-5,
   356/356; integrator-maple was Opus too), and the Gemini integrator (integrator-gemini-1209-2130, holding the lock
   2026-12-09 21:30 to 12-10 06:35) merged nothing. So check whether it wrote any briefs (its sessions are in
   `~/.gemini/antigravity-cli/brain/`); brief writers other than Opus are the only integrator variation we have
   (H558: one Sonnet brief, 28 hopper-written, 15 unknown). Say plainly if the integrator axis can't be separated from
   our data, and what bake-off would separate it. Name the confounders (era, job mix) and where n is too small.
4. Update the proposal with the findings and a routing suggestion; no change to `hopper_settings.toml`.

Checks: the probe's scripts rerun from a clean checkout.

Result line: cost per lasting job by model (and whether the ranking changes from cost per job), and the best and
worst coder × integrator pairs with their n.


### Response

Built the rerunnable probe in `probes/H561-cost-per-lasting-job/` (`analyze_lasting_cost.py`, pure Python stdlib, ~1 s rerun from a clean checkout; outputs `per_job_lasting_cost.csv`, `summary.json`, `report.txt`) and updated `docs/proposals/T368-cost-per-lasting-job.md` with full tables, sensitivity checks, forensic findings on the Gemini integrator stretch, bake-off design, and routing suggestion (no change to `tools/hopper_settings.toml`).

- **Per-job lasting cost (`per_job_lasting_cost.csv`, H200–H560 = 358 jobs; H542/H550 audited primary single-provider cohort = 322 jobs):** Combines each job's H554 NNLS-attributed weekly-quota `%` (equal-budget-share cross-agent scale; also 5h `%` and raw tokens) with every later `coder` or `brief` correction from H550/H552 (`19` direct + `11` post-H200 origin-traced pairs; multi-target repairs `H516` and `H383` split by lines; `william`/design excluded).
- **Per model & Touches score tier:** Per-job ranking is **unchanged** (`sonnet 0.629% < hydrogen 0.884% < opus 1.610% < sol 2.960% < neon 4.305% < astra 13.966%`). Only one single brief-gap outlier (`H503`, `7.94%` Astra+Opus repairing `H371`) causes two narrow sub-table flips (Hydrogen vs. Sonnet per 100 app lines: `0.582%` vs. `0.575%`; Hydrogen vs. Opus inside Touches `4–5`: `2.427%` vs. `2.404%`, `n=7`). **Sol's higher first cost is not paid back**: total repair overhead is only `1.1%–2.6%` (`5.0%` for Hydrogen ex-`H503`), whereas Sol costs `1.4×–4.8×` more upfront in every Touches tier.
- **Coder × integrator matrix & Gemini stretch:** Every merge since H200 (`358/358`) was by `claude-opus-5-5` (zero merge variation). Recovering git trailers and `~/.gemini/antigravity-cli/brain/d5b7c300-0a97-4109-8d60-7d31d572461b/` resolves all 17 H558 `unknown` brief writers: `326` Opus, `29` `hopper` digest templates, **`2` `gemini-4-neon-medium`** (`integrator-gemini-1209-2130` wrote `H408` [Opus coder, 476L, 0 faults] and `H409` [Sonnet coder, spike, 0 faults], committed at `5184088a` after handover, 0 merges), and `1` `claude-sonnet-5-5` revision (`H341`, 0 faults). The integrator axis **cannot be separated** from historical data (0 non-Opus merges, `n=2` Gemini briefs, `hopper` confounded by job kind); `docs/proposals/T368-cost-per-lasting-job.md` §3.4 specifies the alternating-block bake-off needed to separate it.
- **Checks:** `python3 probes/H561-cost-per-lasting-job/analyze_lasting_cost.py` reran cleanly (~1 s); `tools/TEST_YOUR_CODE_FAST.sh` passed (`576 passed, 0 failed`).

Result: Probe `probes/H561-cost-per-lasting-job/` and proposal `docs/proposals/T368-cost-per-lasting-job.md`: cost per lasting job in weekly-quota % (n=322 single-provider H200–H540) is Sonnet 0.629% (plain 0.622%, +1.1%), Hydrogen 0.884% (plain 0.748%, +18.1%; 0.786% ex-H503 brief outlier), Opus 1.610% (plain 1.580%, +1.9%), Sol 2.960% (plain 2.921%, +1.3%), Neon 4.305% (plain 4.196%, +2.6%), Astra 13.966% (n=2) — per-job ranking does not change and Sol does not pay back in any Touches tier; merge integrator is 100% Opus (358/358) and brief writer is 91% Opus (Gemini integrator `gemini-4-neon-medium` wrote only H408/H409, n=2, 0 faults, 0 merges), so the integrator axis cannot be separated; among n>=20 coder × brief-writer cells, best is Sonnet × Opus (0.035 C+B/job, 0.30/1kL, n=115) and worst is Opus × Opus (0.161 C+B/job, 0.81/1kL, n=31, confounded by large job mix).
