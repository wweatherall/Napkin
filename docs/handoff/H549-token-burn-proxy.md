### H549 — Probe: a reliable proxy for token burn, per job size class (T358)

Author: Claude (integrator) | Date: 2026-12-13 | Status: answered | For: large

Item: T358
Completes: T358
Messages: 16:57 opus-integrator: Use H550's pairs.csv (now on main: merge main in) for request item 4, not H542's categories. A later job, H552, will trace where 28 inherited/nearby faults really came from and add origin_job/origin_cause columns; don't wait for it. Write item 4 so it reruns from pairs.csv, and note in your write-up that those 28 aren't yet credited to their origin.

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
Followed the integrator's note: item 4 runs directly from H550's `probes/H550-correction-causes/pairs.csv` (already on our base commit `bb108c2a`, not H542's `(a)/(b)/(c)` categories) and notes in `docs/proposals/T358-token-burn-proxy.md` that the 28 `inherited`/`nearby` faults are not yet credited to their origin (awaiting H552).

Built a pure-Python rerunnable probe in `probes/H549-token-burn-proxy/` (`extract_tokens.py`, `extract_features.py`, `analyze.py`, `README.md`) and replaced the draft in `docs/proposals/T358-token-burn-proxy.md` (no changes to `probes/H542-job-quality/extract_jobs.py` or `tools/hopper_settings.toml`):
1. **Token audit:** 443 of 505 merged jobs have usable real token counts (zero quota-percent backfill: Claude 180/189, Gemini 189/191, Codex 73/110 [53 with API turns], joint 1/1, unknown 0/14). Fixed two log traps: Claude's `napkin-usage.jsonl` only logs last-turn context (read transcripts directly), and `reading_cost.py` overcounted Codex ~50x by interleaving `token_usage_record` and `token_count` (read `event_msg/token_count` alone).
2. **Pre-job proxies & newest-20% chronological holdout (train 354, holdout 89):** No pre-job proxy is reliable for exact token burn (best holds at `holdout R² = +0.353`, median error `1.64x`, and `For: large` median burn drifted 2.4x downward in the newest 20% from 15.5M to 6.3M). However, `log1p(touches_total_files) + h542_rubric` is a reliable ranker (`holdout rho = +0.604` without model, `+0.594` with model; holds inside every size class: `small +0.62`, `medium +0.45`, `large +0.60`) and beats `For:` alone (`+0.46`). `brief_words` overfits (`+0.240 -> -0.104`). Model burn multipliers vs Hydrogen: Neon `1.50x`, Sonnet `1.55x`, Opus `1.83x`, Sol `2.54x`.
3. **Bug fixes vs features at matched `Touches:` size:** Bug fixes are not cheaper (`0.90x` regression-adjusted overall; `0.93x` at 1 file, `1.13x` at 2–3 files, `0.64x` at 4+ files) and carry the same `coder+brief` fault density per 1,000 app lines added (`0.37` vs `0.36/1kL`; `1.47` vs `0.90/1kL` for `coder+brief+william` in `pairs.csv`), looking safer per job (`0.023` vs `0.102`) only because their diffs are 4.5x smaller.
4. **Hand check (15 worst misses):** 8 of 10 worst over-burns had 2 sessions (returns/debug loops, 135–454 turns), 3 of 10 were probes/scenarios with `0` app-code files, and 4 of 5 worst under-burns were mechanical 5–13 file edits finished in 10–19 turns.
5. **Formula & routing:** `log10(tokens) = 6.2731 + 0.1235*ln(1+n_files) + 0.0836*rubric` (with optional model offsets). Sit beside `For:` as an advisory mismatch flag; do not replace `For:`.

Result: Built rerunnable token-burn probe in `probes/H549-token-burn-proxy/` (443/505 merged jobs with real token counts) and wrote `docs/proposals/T358-token-burn-proxy.md`: no pre-job proxy reliably predicts exact burn (`holdout R² = 0.353`, median error `1.64x`), but `log1p(touches_total_files) + h542_rubric` reliably ranks jobs (`holdout rho = +0.604`, holding in all 3 size classes) and should sit beside `For:` as a mismatch flag; at matched `Touches:` size, bug fixes are as costly (`0.90x`, `1.13x` at 2–3 files) and as risky per line (`0.37` vs `0.36` `coder+brief`/1kL on H550 `pairs.csv`) as features. End-to-end probe rerun and `tools/TEST_YOUR_CODE_FAST.sh` passed (536 passed, 0 failed).

Resolution:
