H759: which jobs change both the viewport and the worker, and what that costs; the answer is below (T535).

Rerun from a Napkin checkout: `python3 probes/H759-crossing-jobs/crossing.py` (`--list 60` for one line per job). It
reads `05_Jobs/Napkin/metrics/jobs.jsonl`, the handoff archive and git, and takes a couple of minutes. Numbers below
are as of 2026-12-21, H730 the newest job.

"Crossing" here means a job changed app code (not only tests or notes) in both `viewport/` and `worker/`, counted
among jobs that changed app code at all.

# For William

**Short answer: crossing has not risen. It is back to its usual level after a quiet two days.** I recommend no change
to how briefs are split or how the code is laid out. One thing does need fixing: the scorecard.

## First, the scorecard is measuring some jobs wrongly

24 job records since H655 list the wrong viewport and worker files. When a job's branch ends in "Merge main into the
branch", `job_metrics.sides()` takes that for the job's merge and measures what *main* changed. Several came out as
"0 files" (H672 is one), others as whatever had landed on main meanwhile (H669, H700, H710 show as crossing; they
didn't). The same fault skews files, lines and Touches recall. The script here takes each job's own commit on main.

## 1. Which jobs crossed, and why

| merged jobs | crossing, of those that changed app code |
|---|---|
| H607-H621 | 56% |
| H622-H642 | 42% |
| H646-H664 | 11% |
| H660-H687 | 17% |
| H689-H702 | 18% |
| H710-H730 | 36% |

By week, from the first: 38, 39, 40, 31, 32, 33% (the last week is only 9 jobs). The 10 → 20% you saw (40 vs 20% on
today's card) compares a door-heavy stretch with a stretch of polish jobs that were mostly one-sided.

The nine crossing jobs among the last 40:

| why | jobs |
|---|---|
| The feature needs both: a gesture or preview in the window, and FreeCAD doing it | H665, H672, H675, H699, H714, H717 (6) |
| The brief bundled separate things from one of your door sessions | H709 (1) |
| The code's layout: the typed-length reading is written twice, in `units.gd` and `length_input.py` | H715, H724 (2) |

Across all 133 crossing jobs, 24 changed 10 lines or fewer on one side.

## 2. What crossing costs

Last 150 jobs that changed app code:

| | viewport only (73) | worker only (33) | both (43) |
|---|---|---|---|
| app lines changed (median) | 72 | 94 | 210 |
| jobs returned at least once | 7% | 9% | 21% |
| minutes to merge (median) | 25 | 35 | 52 |
| departures from the brief | 0.9 | 1.1 | 2.1 |
| hit a conflict merging main | 11% | 3% | 19% |
| ... in app code | 7% | 0% | 9% |
| code files the brief's Touches foresaw | 69% | 80% | 55% |

Much of that is size: a crossing job is two to three times as big. Comparing like with like (last 300 jobs, by size):

| returned at least once | viewport only | worker only | both |
|---|---|---|---|
| under 71 lines | 2% | 6% | 15% (13 jobs) |
| 71-238 lines | 4% | 11% | 7% (30) |
| 239 lines or more | 7% | 8% | 19% (58) |

- Time to merge: large crossing jobs take 52 minutes, between viewport's 31 and worker's 62.
- Conflicts: mostly in record files (worker feedback, the handoff, the dependency map), not app code.
- What stays higher at the same size: departures (large: 2.6 vs 1.6 and 1.2) and files the brief didn't name
  (recall 57% vs 75% and 76%). The ones missed most: `docs/protocol.md`, `worker/serve.py`, `viewport/main.gd`,
  `worker/model.py`, `worker/test_op_contracts.py`. A change to what an action sends touches the same set each time.
- The groups are small, so read a few points of difference as noise.

## 3. Does it matter?

Not much. Recent crossing jobs are the door's work: 8 of the 9 name the door or a tenon where they came from, against
14 of 31 one-sided jobs. Ties, stopped chamfers and array tenons are features you feel in the window *and* need
FreeCAD to build. They are bigger, so they cost more per job, not clearly more per line.

## 4. What would help

1. **Fix the scorecard** (a small engine job): `sides()` should use the job's commit on main; the "crossing" line
   should count app code among jobs that changed app code; rebuild the 24 rows. Recommended.
2. **Cheap, optional:** when a brief changes what an action carries, list the usual companions in Touches
   (`docs/protocol.md` and its pending note, `worker/model.py`, `worker/test_op_contracts.py`,
   `worker/protocol_spec.py`). That should cut some departures.
3. **Don't split crossing features into two briefs.** A preview and FreeCAD's answer have to agree (P21); two jobs
   would add a merge and a place to disagree.
4. **Don't move code or change the protocol for this.** The one duplicate pair found, typed lengths, already has a
   table that checks both sides agree.
