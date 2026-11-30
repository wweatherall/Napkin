# T193: score a candidate test against what a group of tests caught (draft)

William, 2026-11-30: "What I would like is some jobs where the worker goes through each group of tests and
reduces it down to one composite test. Then tests it for bug coverage. See if we can't get full coverage with
something faster." T194-T196 do the groups; this job gives them the measuring tool.

## Why
The dense set picks whole files, so it can't keep a slow file's few unique catches without its whole cost.
Per file (2026-11-30 run, scratch/mutation/results.jsonl): test_combos catches 1,560 mutants, 12 of them alone;
test_outside_save catches 437, 63 alone, and takes 29.5 s. A composite keeps the unique part. To know it did,
a worker needs "of the mutants these files caught, how many does my composite catch?", in minutes: rerunning only
those mutants, not all 8,464.

## What changes
1. `mutate.py --targets-from worker/test_a.py,worker/test_b.py` builds the target set from the saved results:
   every mutant one of those files killed (with the check names that killed it), written to
   scratch/mutation/targets-<name>.json.
2. `mutate.py --score <test command or file> --targets <targets file> [--lanes N]` reruns only the target
   mutants against the candidate test and reports: kept N of M; the median and total seconds; and every lost
   mutant with its id, function, operator and the old check names that caught it (that list is the worker's
   to-do). Results go to scratch/mutation/score-<name>.jsonl, not results.jsonl.
3. `--score` also accepts a scenario model list (`worker/test_scenario.py -- --models 99_x.py,99_y.py`) so a
   composite built as scenario models can be scored alone.

4. `--modules a.py,b.py` limits targets and scoring to mutants in those files. First use: the dense set against
   the full test in serve.py, session.py, drawing.py and length_input.py, the four modules where the dense set
   keeps least (55%, 88%, 0% before the bookcase, 76% of the full test's catches; estimate from the 2026-11-30 run).

## Rules for the composite jobs (T194-T196), recorded here once
- **Don't delete the old tests.** A composite replaces a group in the quick test's dense set only when it keeps
  every target mutant, or each loss is listed with why it doesn't matter (an equivalent mutant, a log message).
  The old files then run in the pre-merge test only, or nightly; the integrator decides the move after reading the
  score.
- **Behaviour, not just mutants.** Every named check in the old files that guards a behaviour (a ruling, a bug
  that happened) keeps a named check in the composite, even if no mutant needs it: tests are the project's
  memory (CLAUDE.md). Merge checks that test the same behaviour; list the ones dropped and the composite check
  that covers each.
- **Faster is the point:** report the composite's clean time against the group's total.
- The composite jobs don't edit tests/dense_set.json or the gate scripts; the integrator wires a composite in.

## Checks
- `targets: built from saved results, no rerun` and `targets: a mutant killed by two group files appears once`.
- `score: a candidate that catches everything reports kept M of M` and `score: a lost mutant is listed with the
  old check names` (small fixture repo, as test_mutate.py already does).
- `score: results go to their own file; results.jsonl unchanged`.
