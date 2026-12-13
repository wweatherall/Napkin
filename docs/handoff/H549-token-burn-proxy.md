### H549 — Probe: a reliable proxy for token burn, per job size class (T358)

Author: Claude (integrator) | Date: 2026-12-13 | Status: queued (after H550) | For: large

Item: T358
Completes: T358
Kind: investigation
Brief effort: files_read=4 questions=0 revisions=0 full=false

References: William, 2026-12-13: "find a reliable proxy for token burn on the different job size classes", and "if
something is complex enough to cause a bug the fix may also be." H542 (`probes/H542-job-quality/`,
`docs/proposals/job-quality-probe.md` section 4) found no strong pre-job predictor of cost: within-model rank
correlation with 5-hour quota was 0.34-0.64 at best (`For:` size on Sol 0.64; its 0-5 rubric 0.38-0.47). It measured
cost as quota percent, which is skewed by coders running at once and differs per provider, and it never tried what a
job has to read.

Touches: docs/proposals/T358-token-burn-proxy.md (not probes/H542-job-quality/extract_jobs.py: read and reused, not changed)

Request:
1. **Cost, measured properly.** Per merged job: tokens in, tokens out, cached-read tokens where the agent reports them,
   and turns, from `docs/metrics/jobs.jsonl`, `.git/napkin-usage.jsonl` (the `[usage] ... M in / k out` lines merges
   print) and `tools/reading_cost.py`. Sum attempts and resumes of one job. Say how many jobs have usable counts per
   agent, and drop or flag the rest; don't fill gaps with quota percent.
2. **Candidate proxies known before the job**, beyond H542's: lines and functions in the Touches files; callers of the
   touched functions (`tools/dependency_map.py callers`); size of the folder guides a coder must read
   (`viewport/CLAUDE.md` and the like); brief length; the reading path's length; how many tests cover the touched
   files (`tests/test_coverage.json`); kind (bug, feature, tooling, test fix, investigation); whether the brief names
   a reproducer. Also H542's: code files in Touches, parts crossed, `For:`, its 0-5 rubric.
3. **Fit per size class** (`small`, `medium`, `large`) and per model, and pooled with model as a factor. Report rank
   correlation and how much of the spread in log tokens each proxy, and the best two or three together, explain.
   Hold back the newest fifth of jobs to check the fit. A proxy is "reliable" only if it holds on that held-back part.
4. **William's second question:** are bug fixes cheaper or safer than features once size is matched? Compare by kind,
   at matched Touches size: tokens, and corrections within 14 days (use H550's re-read causes, `pairs.csv`, not H542's (a)/(b)/(c)), counting a later fix to the
   same lines as a correction of the fix. Say plainly if bug fixes are as costly or risky as the bugs they fix.
5. **Hand check:** 15 jobs whose cost the best proxy got most wrong; one line each on why.
6. `docs/proposals/T358-token-burn-proxy.md` (replace the draft): the proxy (or that none is reliable, and the best there is), a formula a
   script can compute from a brief, and whether it should replace or sit beside `For:` in routing. No change to
   `tools/hopper_settings.toml`: routing is William's call.

New files go in a new folder named for this job under probes/. Read-only on `.git/`, `docs/metrics/` and William's feedback bundles.

Checks: the probe reruns end to end from its README; `tools/TEST_YOUR_CODE_FAST.sh`.

Response —

Resolution:
