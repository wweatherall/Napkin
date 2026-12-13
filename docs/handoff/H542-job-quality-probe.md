### H542 — Probe: which jobs' work holds up, and why: a per-job quality record to route jobs by

Author: opus-integrator | Date: 2026-12-13 | Status: answered | For: large, gemini

Kind: research
Brief effort: files_read=4 questions=0 revisions=0 full=false

References: William, 2026-12-13: "I feel like we need some sort of rating for a job of whether it's work later gets fixed
(and then whether it is my fault or the coder's that the older work needed fixing)"; "codex code w/ opus integrator had
lower levels of later bugs caused. I think having opus coded and opus integrator may be suboptimal"; "Opus's later bug fix
rating seems much higher than my experience with Opus feels like"; "The goal with this probe is to find out information
that will help us in assigning jobs in the future so we can move at a higher velocity in the code base"; "Gemini could
also give us some thoughts on what makes jobs complex (token burn / lines and files changed maybe is a useful unit)".
The integrator's first cut (2026-12-13, in chat): over ~300 merged jobs, returns were rare for every model and a "later
bug brief names this job" count gave Opus large 30%, Sonnet small 10%, Sol medium 10%, Gemini hydrogen medium 8%; that
count is crude (a later brief naming a job isn't proof the job was at fault). T186 (job metrics), P89/P95 (routing).

Data (read, don't change): `docs/metrics/jobs.jsonl` (per merge: attempts, returns, regates, lines, files, departures,
touches missed); `.git/napkin-usage.jsonl` (per take/done: agent, model, quota_deltas, tokens, duration, concurrency);
`.git/napkin-job-attempts.jsonl`; briefs and responses in `docs/handoff-archive.md` and `docs/handoff/`; `docs/follow-ups.md`;
`docs/worker-feedback.md`; `03_Past_Decisions/` (rulings that replaced earlier ones); William's bundles in
`~/Documents/Napkin/Feedback/` (via `tools/READ_WILLIAMS_FEEDBACK.py --no-mark`, never marking them read); git history
(`git log`, `git blame`, merge commits `Merge <branch>: H…`). Which integrator wrote and merged each brief: the brief's
Author line and the merge commit's session trailer.

Touches: probes/H542-job-quality/ (new: scripts, the per-job table), docs/proposals/job-quality-probe.md (new),
docs/handoff/H542-job-quality-probe.md

Request (no app code; scripts in the probe folder, rerunnable):
1. A per-job table (CSV, one row per merged job since H200) with, for each job:
   - who: agent, model, thinking level, the integrator that briefed it and the one that merged it;
   - size (the brief's For:) and a complexity rating you derive (step 3), quota used (5-hour and weekly, and flag it when
     the job ran beside others: concurrency), tokens in/out, wall time, lines and files changed, parts crossed
     (worker/viewport/tools), FreeCAD internals touched;
   - send-backs: returns, regates, failed gates, integrator time (`review_s`, minutes to merge), questions asked;
   - **corrections**: lines this job added that a later job changed or removed within 14 days (git blame survival, per
     merge), and which later jobs those were. For each correcting job, classify why: (a) the coder got it wrong against
     its brief, (b) the brief was wrong or missing something the integrator should have said, (c) a design question only
     William could settle (he specified it later: "thoughtless design that needs specification from me"), (d) normal
     follow-on work, not a correction (a planned next step, new feature on top). Read the briefs, responses and diffs to
     decide; give one line of evidence each.
   - **landmines**: smells this job introduced that later caused trouble or will: test-only hooks in app code, broad
     excepts, duplicated logic, magic numbers outside Tunables, reaching through objects, very long functions, skipped
     tests, "not tried in the app". Count, and name the worst.
   - **future refactors**: later refactor jobs that had to undo or reshape this job's structure, with the same (a)-(d)
     attribution.
   - **partial work**: did the response say it did only part ("left", "not done", "kept small"), and was a follow-up
     needed (H523 → H533 is one).
2. Score the crude count against yours: for Opus, Sonnet, Sol, Astra, Gemini hydrogen and neon, the corrections rate split
   by (a)/(b)/(c)/(d). Test William's hunch directly: Opus-coded vs Codex-coded jobs under an Opus integrator, at matched
   complexity. Name the confounders (Opus got the hardest jobs; eras; the brief writer) and how you controlled for them.
3. Complexity: propose a rubric that predicts corrections and quota better than size does. Try candidates (lines, files,
   parts crossed, FreeCAD internals, geometry, undo/document path, tokens per changed line, a brief's open questions) and
   report which predict best; say how an integrator would rate a new brief with it in under a minute.
4. Hand-check: read 30 jobs in full (5 per model family, mixed sizes) and say whether your automatic classification
   agreed; report the agreement rate.
5. `docs/proposals/job-quality-probe.md`: the findings, a routing table (which model for which complexity × size, by
   expected corrections and quota per useful line), what to record from now on at merge so this needs no probe next time
   (fields for `jobs.jsonl`), and 2–3 bake-offs worth running to settle what the data can't.

Result line: the corrections rate by model with (a)/(b)/(c) split, the best complexity predictor, and the routing change you'd make.

Response:
Completed the rerunnable quality probe in `probes/H542-job-quality/` (`extract_jobs.py`, `classify_corrections.py`, `analyze.py`, `per_job_quality.csv`, `hand_check_30.csv`, `README.md`) and wrote the full findings, routing table, `jobs.jsonl` schema additions, and 3 bake-offs in `docs/proposals/job-quality-probe.md`.

Key findings across all 338 merged jobs since H200 (270 app-code jobs, 813 14-day `git blame --first-parent` pairs):
- **Corrections by model** — raw 14-day blame `(a) coder / (b) brief / (c) William` (and noise-filtered `>=3L or explicitly named` `(a)` rate):
  - **Opus 5.5** (n=33): `33.3% / 0.0% / 15.2%` (`45.5%` any a+b+c; `21.2%` filtered `(a)`, `2.25` (a)/1k app L)
  - **Gemini Neon** (n=20): `30.0% / 10.0% / 15.0%` (`40.0%` any; `20.0%` filtered `(a)`, `1.12` (a)/1k app L on 396L median diffs)
  - **Gemini Hydrogen** (n=83): `14.5% / 2.4% / 7.2%` (`19.3%` any; `10.8%` filtered `(a)`, `1.43` (a)/1k app L)
  - **Codex Sol** (n=69): `10.1% / 8.7% / 7.2%` (`24.6%` any; `2.9%` filtered `(a)`, `0.69` (a)/1k app L)
  - **Sonnet 5.5** (n=128): `7.8% / 1.6% / 4.7%` (`11.7%` any; `4.7%` filtered `(a)`, `0.92` (a)/1k app L; note 2.6d median exposure)
  - **Codex Astra** (n=2): `0.0% / 0.0% / 0.0%` (only 2 jobs, 1.3d median exposure — needs a bake-off)
- **William's hunch confirmed (matched Opus-integrator slice: `>=100` app lines, `>=3` days exposure):** Opus-coded jobs had `60.0%` `(a)` (`1.99`/1kL, `0.0%` `(b)`) vs Codex Sol's `18.5%` `(a)` (`0.86`/1kL, `14.8%` `(b)`), and `66.7%` vs `20.0%` (`2.10` vs `0.78`/1kL) on features alone — showing a clear same-model blind spot when Opus codes under an Opus integrator.
- **Complexity:** Pre-job `touches_predicted` app-code file count (`AUC 0.762`, `0.784` post-P89) and our 15-second 0–5 rubric (`AUC 0.753` post-P89) beat `For:` size (`0.709`); post-hoc `app_lines_added` is strongest (`0.823`); `tokens_per_line` is negatively correlated (`AUC 0.373`, `rho=-0.181`).
- **Hand-check (30 jobs, 5 Opus / 5 Sonnet / 6 Sol / 2 Astra / 6 Hydrogen / 6 Neon):** `24/30 = 80.0%` exact agreement; all 6 disagreements were 1–2 line incidental git-blame false positives on big migrations/renames.
- **Verification:** Ran `probes/H542-job-quality/extract_jobs.py`, `classify_corrections.py`, `analyze.py` end-to-end and `tools/TEST_YOUR_CODE_FAST.sh`.

Result: probes/H542-job-quality/ & docs/proposals/job-quality-probe.md; corrections (a/b/c, raw 14d blame; filtered >=3L/named (a)): Opus 33.3%/0.0%/15.2% (21.2%), Neon 30.0%/10.0%/15.0% (20.0%), Hydrogen 14.5%/2.4%/7.2% (10.8%), Sol 10.1%/8.7%/7.2% (2.9%), Sonnet 7.8%/1.6%/4.7% (4.7%), Astra 0%/0%/0% (n=2, 1.3d exp); 30-job hand-check 24/30 (80.0%) agreement; best pre-job complexity predictor is `touches_predicted` app-code file count (AUC 0.784 vs `For:` size 0.709; 0–5 rubric 0.753; post-hoc `app_lines_added` 0.823; `tokens_per_line` negative at 0.373); routing change: drop `claude:opus` from default `large` coding routes under Opus integrator (`large = [sol, neon, astra]` pending Astra bake-off), put `sonnet` + `sol` ahead of `hydrogen` on `medium` (2–3pt), keep `hydrogen` first on `small` (0–1pt).
