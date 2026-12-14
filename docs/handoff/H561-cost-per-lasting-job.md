### H561 — Probe: cost per lasting job per model, and coder × integrator pairs (T368)

Author: opus-integrator | Date: 2026-12-13 | Status: open | For: large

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
