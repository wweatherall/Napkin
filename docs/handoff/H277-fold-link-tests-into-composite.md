### H277 — Fold test_serve, test_outside_save and test_length_protocol into the link composite and retire them

Author: Claude (integrator) | Date: 2026-12-03 | Status: queued (after H276) | For: medium

Completes: T224

References: William, 2026-12-03: "merge the duplicate tests". G18 (a test that costs more than it catches is merged
or retired), G19, T194 (worker/test_link_composite.py "distills" these files), H276 (the same job for eight files
with nothing unique; follow its method).

Today (2026-12-03, mutation run of 12-02 at 44fb957, tests/kill_matrix.json): test_link_composite.py repeats these
three files but they still catch mutants it misses, and two of them are the slowest worker tests:

| File | Median time per run | Mutants caught by no other test | Timeouts under mutation |
|---|---|---|---|
| worker/test_serve.py | 34.7 s | 66 | 4 |
| worker/test_outside_save.py | 29.4 s | 2 | 679 |
| worker/test_length_protocol.py | under 1 s | 0 | 52 |

`python3 tools/kill_matrix.py --report` lists the survivors by function; `python3 tools/mutate.py --targets-from
worker/test_serve.py --name serve` builds the set of mutants a file catches, and `--score <candidate>` says how many a
candidate keeps (H243).

Reading path: worker/test_link_composite.py (its scripted session and timers); worker/test_serve.py and
worker/test_outside_save.py (what each checks that the composite doesn't: diff the printed check names first);
worker/CLAUDE.md "Composites repeat older files' checks" (H276 will have rewritten it).

Touches: worker/test_serve.py, worker/test_outside_save.py, worker/test_length_protocol.py (deleted),
worker/test_link_composite.py, worker/CLAUDE.md (the twin paragraph), tests/dense_set.json (only if a retired
file is listed), tests/test_inventory.json, tests/test_coverage.json, tests/dense_tree_draft.json, and any ruling in
03_Past_Decisions/rulings/ whose Where line names a retired file (repoint with `python3 tools/log.py set <ID>
--where`).

Request:
1. For each of the three files, build its target set with `mutate.py --targets-from` and score test_link_composite.py
   against it. Add to the composite the checks it needs to keep every mutant the old file caught alone (66 + 2), and
   every check name the old file prints and the composite doesn't (a named behaviour keeps its test). Keep the
   composite's own timers short (SERVE_IDLE_SAVE_S and friends) so it stays near its ~8 s.
2. Find out why test_outside_save.py timed out 679 times under mutation (most likely a wait with no deadline when the
   worker misbehaves). Whatever the composite takes over from it gets a deadline, so a broken worker fails the check
   in seconds instead of hanging it.
3. Delete the three files with `git rm`; repoint rulings and docs that name them as H276 did; regenerate
   `python3 tools/test_inventory.py`, `--coverage`, and `python3 tools/kill_matrix.py --tree`.

Checks: the composite's new checks (no other new tests). `tools/TEST_YOUR_CODE_FAST.sh` and the full feature suite
pass. `mutate.py --score worker/test_link_composite.py` against each old file's targets keeps all of them; put the
three scores in the result.

What can fail:
- A behaviour of the worker link (idle save, watch, exit) checked only by a retired file: step 1's name diff.
- The composite grows slow by copying test_serve's waits: step 1 keeps its timers short; say its time before and after.

Result line: per old file, targets kept / total and check names added; why outside_save hung and the deadline added;
the composite's time before and after; the full feature suite's time before and after.

Brief effort: files_read=5 questions=0 revisions=0 full=false
Kind: tooling
