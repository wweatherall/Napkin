### H542 — Probe: which jobs' work holds up, and why: a per-job quality record to route jobs by

Author: opus-integrator | Date: 2026-12-13 | Status: open | For: large, gemini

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
