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

## How good was the brief (the brief writer's predictions, checked at merge)

The same row also scores the brief:

| Field | Meaning |
|---|---|
| touches_predicted | the brief's Touches paths (`handoff.py touches()`) |
| touches_missed | files the job changed that the brief didn't name, each tagged `code`, `test`, `fixture/reference` or `doc` |
| touches_unused | files the brief named that the job didn't change |
| touches_recall | predicted ∩ changed / changed (code files only) |
| fail_cases_hit | "What can fail" cases that got a named check / cases listed |
| brief_effort | at brief time: files read to write it, questions to William, revisions after a worker question, `full` if it needed a spike first |

A missed **code** file is the interesting one: it means something is coupled that the brief writer couldn't
see from the code's structure. Missed tests and fixtures are mostly mechanical fan-out (still worth knowing:
e.g. H200's "new op prefixes need a counters entry in document.gd").

## The scorecard: `python3 tools/job_metrics.py card` (numbers below are made up, to show the layout)

```
Last 20 jobs vs the 20 before          now    before
  files touched (median)                 5       7
  jobs crossing viewport + worker      40%     55%
  returns per job                      0.15    0.30
  departures from the brief per job    0.6     0.9
  minutes to merge (median)             38      52
  brief Touches recall (code files)     82%     70%

Files most often missed by briefs (last 40 jobs)      missed  in jobs
  viewport/document.gd  (op prefix counters)              6        9
  viewport/tests/quick/press.gd                           4        5
  -> candidates for a structural fix: make the coupling explicit or remove it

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

## First look (2026-11-29, by hand, last 34 merged jobs)
Code files the brief's Touches missed (scenario files left out): H232 history.gd, main.gd, presenter.gd,
serve.py; H200 document.gd, presenter.gd, tool_context.gd; H212 tool_context.gd, push_tool.gd; H201
property_panel.gd; H231, H210 keys.gd; H208, H204 RUN_ONE_TEST.sh. 26 of 34 briefs missed nothing; the misses
cluster in jobs that add or change an op (document.gd, tool_context.gd, presenter.gd), which is T184's ground.

## Findings become to-dos (William, 2026-11-29)
Every 10 merges (and after a mutation run), `job_metrics.py findings` checks the rows and writes each new finding
as a line in `docs/follow-ups.md`, which the to-do habit (tools/org_todos.py) already turns into a
waiting_on_integrator to-do with wiki links. A finding is one of:
- a code file a brief missed in 3 or more of the last 20 jobs ("hidden coupling: <file>, missed in H..., H..., H...")
- a card number worse than the 20 jobs before by a set margin (tunable)
- after a mutation run: a file whose catch rate is under 50%, or fell 10 points since the last run
Each finding names its evidence (job IDs or the mutation run) and, for every job in it, links that job's
worker-feedback entries (Obsidian heading links into docs/worker-feedback.md) and quotes the feedback lines that
mention the finding's file, so the to-do carries the coders' own words beside the numbers. Mutation findings link
the feedback of the last jobs that changed the weak file. It is written once; when the integrator turns it
into a Work list item or dismisses it, the follow-up is closed and the to-do goes away. Findings that need
William's call become Work list items marked "your call" (waiting_on_William).

## A review every N jobs (William, 2026-11-29)
Every `review_every` merges (a setting in tools/hopper_settings.toml, starting at 10; William may raise it to 20 or
40 when things run smoothly), one to-do is written for William even when nothing was found:
"Review of jobs H... to H...": the card for those jobs against the ones before, links to that round's findings,
and a short summary of their coder feedback with a link to each entry. Ticking it off (or the next review
arriving) closes it. The setting goes in the decision log's Tunables table when built.
