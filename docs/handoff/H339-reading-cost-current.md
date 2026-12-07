### H339 — Keep the reading cost data current

Author: Claude (integrator) | Date: 2026-12-07 | Status: open | For: small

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
