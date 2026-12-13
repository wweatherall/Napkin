### H550 — Probe: the real cause of each correction H542 counted (T359)

Author: Claude (integrator) | Date: 2026-12-13 | Status: open | For: large, claude

Item: T359
Completes: T359
Kind: investigation
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: William, 2026-12-13: "What I care about is the cause of the line changes (feature additions shouldn't be
included)." H542 (`probes/H542-job-quality/`, `docs/proposals/job-quality-probe.md`) found, by `git blame`, every
line a job added that a later commit changed within 14 days, then sorted each change in
`classify_corrections.py` `classify_pair` by the later commit's kind and title keywords: any later bug job, and any
small-fixes commit not worded like a feel tweak, counts as (a) the source coder's error, without checking the bug was
in the source job's lines or caused by them. (b) brief gap needs the later brief to say so in words, so Opus's 0% (b)
may only be wording. Its 30-job hand check was by the same model. H549 (token-burn probe) waits for this: its bug-vs-
feature comparison uses these causes.

Touches: docs/proposals/T359-correction-causes.md (not probes/H542-job-quality/classify_corrections.py: rerun to regenerate its pairs, not changed)

Request:
1. Regenerate H542's pairs (`extract_jobs.py`, `classify_corrections.py`; under a minute, see its README). Take every
   pair it put in (a), (b) or (c), plus a random 40 of its (d), into a new folder named for this job under probes/.
2. **Read each one**, not its title: the later commit's diff on those lines, the bug report or brief it answered
   (handoff archive, William's feedback via `tools/READ_WILLIAMS_FEEDBACK.py --no-mark`, follow-ups), and the source
   job's brief and diff. For each, record with one line of evidence:
   - **Cause:** `coder` (the source job's code was wrong against its brief), `brief` (the code did what the brief
     said; the brief was wrong or silent), `william` (William changed his mind or specified more after trying it),
     `inherited` (the bug was older; the source job only moved or touched the line), `nearby` (the fix rewrote the
     line but the fault was elsewhere), `feature` (new behaviour, not a fault: leave it out), or `unclear`.
   - **Severity:** what the user would have seen (crash, wrong model, wrong feel, nothing visible).
3. A table per model and per `For:` size: H542's numbers next to the re-read ones, per job and per 1,000 added lines,
   counting only `coder`, `brief` and `william`. Say which of H542's findings survive: the model ranking, Opus's 0%
   brief gaps and the "same-model blind spot", Neon's rate.
4. Mark every pair where the source job was coded by Opus or Sonnet: you're the same family, so say so; William
   spot-checks a sample of those, and of 15 others chosen at random, listed in the write-up with links.
5. Write `docs/proposals/T359-correction-causes.md` (replace the draft) and a `pairs.csv` beside the probe with every
   reading, so H549 can use it. No change to `tools/hopper_settings.toml`.

Read-only on `.git/`, `docs/metrics/` and William's feedback bundles.

Checks: the probe reruns from its README; `tools/TEST_YOUR_CODE_FAST.sh`.

Response —

Resolution:
