### H339 — Keep the reading cost data current

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: small

Completes: T268

References: H216 and H227 (built tools/reading_cost.py), T175, T214, follow-up H272 ("tests/reading_cost.json is
stale"), G15 (workflow tools get no tests).

Today: `python3 tools/reading_cost.py --all` writes tests/reading_cost.json, but nothing runs it: it was last
written 2026-11-28 (H216) until the integrator refreshed it by hand on 2026-12-07 (333 jobs, 172 measured). Job
metrics are recorded at each merge by tools/job_metrics.py (~640, the "Record job metrics" commit). Jobs done by one
session that took several jobs in a row (H332, H333 and H334 on one Claude branch) come out "missing transcript".

Touches: tools/job_metrics.py, tools/reading_cost.py, docs/integrator.md (where reading cost is described), remove
the H272 line from docs/follow-ups.md.

Request: when job metrics are recorded for a merged job, also measure that job (`reading_cost.py <job>`) and update
its row in tests/reading_cost.json in the same commit; fail open (a measuring error is printed, the merge goes on).
Match a transcript to each job when one session took several jobs (split by the time each job was taken and done).

Checks: describe one merge whose metrics commit also updated reading_cost.json; H332-H334 measured after a rerun of
`--all`.

Result line: jobs measured after the change, and how many are still missing and why.

Kind: tooling

Result: 200 of 333 jobs measured (was 172); 133 missing: about 95 are H001-H061-era jobs with no ledger entry, queue session or transcript claim, and 38 (H062-H064, H083, H122, H195-H233 etc.) have a recorded session whose transcript is gone. Cause of H332-H334 (and many others): Claude transcripts hold `api-request-blob` rows with no timestamp that repeat tool results and blanked each claim's finish time, so the claim never matched; and attempts recorded transcript_id null. Fixed in read_claude (skip non-user/assistant rows) and find_attempts (a Claude attempt's real session ID names its transcript); H332-H334 now measured (each its own session; attempts split by their start/end times). New: job_metrics.measure_reading, called in record_committed before the commit, so the one 'Record job metrics' commit also carries the row (fail open: an error is printed). Check: measure_reading on H332-H334 filled their rows and an unknown job (H999) printed 'failed' and carried on; no live merge run.

Changed from the brief: tests/reading_cost.json added to record_committed's paths (needed to land in the same commit); the H272 line removed as asked.

Response — Claude, 2026-12-07: Done on branch claude/h339-reading-cost-current (commits 58595f5e + result). Quick test passes (682 viewport, all feature tests). Reading cost is now measured in the metrics commit (job_metrics.measure_reading, fail open) and Claude attempt matching is fixed; see Result. Open: no live merge was run; ~95 early jobs have no transcript to find.
