# T186: every merged job records how hard it was (draft)

The hopper already keeps attempts (`.git/napkin-job-attempts.jsonl`: job, agent, start, end, reason) and the
worker's answers (`docs/worker-feedback.md`). Nothing joins them or adds what the merge knows.

## One row per merged job: `docs/metrics/jobs.jsonl` (committed with the merge)

```json
{"job": "H232", "merged": "2026-11-29T11:40", "agent": "codex", "kind": "feature",
 "minutes_to_merge": 41, "attempts": 1, "returns": 0, "regates": 0,
 "files": 6, "lines": 212, "parts": ["viewport", "worker"],
 "departures": 1, "questions": 0, "freecad": "took: Draft link arrays keep Placement per element",
 "feedback": "docs/worker-feedback.md#2026-11-29-1133--h232"}
```

| Field | From |
|---|---|
| minutes_to_merge, attempts, returns | attempts file (first start to merge; reason "returned") |
| regates | MERGE_JOB.py's own count of gate runs for this job |
| files, lines, parts | `git diff --stat` of the job's branch against its merge base; parts = viewport / worker / tools / docs |
| departures | `Changed from the brief:` lines in the response (P44) |
| questions | questions answered for the job (ANSWER_A_WORKERS_QUESTION.py) |
| freecad | the response's `From FreeCAD:` line, or "" |
| feedback | a link to that job's worker-feedback entries: the qualitative side of the same row |

Written by `tools/job_metrics.py record H0NN`, called by MERGE_JOB.py after a successful merge. If recording
fails it says so and the merge still stands (numbers never block a merge).
`job_metrics.py backfill` fills rows for past jobs from git history and the archive where it can (blank where
it can't).

## The scorecard: `python3 tools/job_metrics.py card`

```
Last 20 jobs vs the 20 before          now    before
  files touched (median)                 5       7
  jobs crossing viewport + worker      40%     55%
  returns per job                      0.15    0.30
  departures from the brief per job    0.6     0.9
  minutes to merge (median)             38      52

How rigorous are the rules
  Active rulings with a named check     71%   (n of N)
  op fields checked inside, not "an object"  80%
  viewport predictions compared with FreeCAD (P21)  9 of 12
  mutation catch rate (last run)         70%
```

It also lists the feedback lines of the jobs with the most returns or departures, so the numbers come with
the reasons. The integrator shows it to William on request; it's not part of the gate.

## Checks
- a fixture job merged in a temp repo gets one row with every field
- a failing recorder doesn't fail the merge
- the card's numbers from a fixed jobs.jsonl
- feedback link resolves to the right entry
