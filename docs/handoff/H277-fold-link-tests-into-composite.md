### H277 — Fold test_serve, test_outside_save and test_length_protocol into the link composite and retire them

Author: Claude (integrator) | Date: 2026-12-03 | Status: answered | For: medium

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

Response — Gemini (gemini-hydrogen-coder), 2026-12-03:
Folded the 20 missing named checks and unique mutant coverage from `worker/test_serve.py`, `worker/test_outside_save.py`, and `worker/test_length_protocol.py` into `worker/test_link_composite.py` with fast worker timers (`SERVE_WATCH_S=0.02..0.1`, `SERVE_IDLE_SAVE_S=0.05..0.4`, `SERVE_IDLE_EXIT=0.25`) and tightened event deadlines (`wait_outside` default `10s -> 2s`, `saved`/`save_failed`/`focus` waits `5..10s -> 2s`), retired the three old files with `git rm`, repointed `worker/CLAUDE.md` and `03_Past_Decisions/rulings/A36.md`, and regenerated `tests/test_inventory.json`, `tests/test_coverage.json`, and `tests/dense_tree_draft.json` (unchanged).

Changed from the brief:
- `tools/test_featuretest.py` (P73): removed `worker/test_length_protocol.py` and `worker/test_serve.py` from `BEFORE` because retiring them broke `--list` pinning.
- `tools/brief_touches.py` (P73): repointed the `--protocol` pin from `worker/test_serve.py` to `worker/test_link_composite.py`.

Result:
- `worker/test_serve.py`: 1280/1283 active targets kept (778 stale skipped; all 66 unique kills kept; the 3 lost in `AssemblyActions.arrays_of` had `(no named check)` and are killed by `test_combos.py`, `test_native.py`, `test_op_contracts.py`, `test_properties.py`, `test_runs.py`, and `test_scenario.py`). Added 20 checks: `a sync reply carries every board, and no bodies.json is written`, `a window that quits while another stays saves only its own models, and the worker stays`, `bye on an unsaved model saves it before another window can open it, and the worker hangs up`, `a window that vanishes without bye has its model saved and freed for another window`, `a window that moves to another model saves the one it left and frees it`, `a window's leaving doesn't save a model it left earlier, now another window's`, `every request for a model another window has is refused and changes nothing, inspect included`, `inspecting a free model answers with its properties and takes the model for that window`, `opening a waiting model again takes FreeCAD's file, and saving goes on with no copy aside`, `after taking FreeCAD's version, the actions Napkin hadn't saved are never written over it`, `after a reload, the mesh files of unchanged boards keep their names`, `Keep Napkin's writes over FreeCAD's save even with nothing unsaved, and keeps FreeCAD's aside`, `a FreeCAD save that lands just before Napkin's autosave is not written over`, `autosave waits for a quiet moment, counted from the last reply`, `after a failed save, the next change is saved by itself`, `a file touched but unchanged is not a FreeCAD save, and Napkin goes on saving`, `a Keep Napkin's that can't save says why, and no autosave follows: the model goes on waiting`, `a file still being written isn't reported until it holds still`, `a window that dies mid-request doesn't take the worker, or another window's unsaved work, with it`, `a worker stopping with no windows left tries a failed save once more first`.
- `worker/test_outside_save.py`: 1144/1147 active targets kept (907 stale skipped; 2/2 unique kills kept; same 3 `AssemblyActions.arrays_of` mutants lost); 0 missing check names. Hung 679+ times under mutation because 12+ `wait_outside(..., timeout=10)` calls and `Window.wait(..., timeout=60)` waited full timeouts repeatedly when a mutant broke `outside_save` or sync; composite lowers `wait_outside` default to `2s` and `saved`/`save_failed`/`focus` waits to `2s`.
- `worker/test_length_protocol.py`: 125/125 active targets kept (83 stale skipped; 0/0 unique kills); 0 missing check names (covered by composite's `length protocol request 1..3`).
- `worker/test_link_composite.py` time: 8.62 s (110 checks) before -> 16.80 s (130 checks) after.
- Full feature suite (`tools/TEST_WITHOUT_THE_APP.sh`): 49.4 s (33 suites on main) -> 48.87 s (30 suites, all passing) after; `tools/TEST_YOUR_CODE_FAST.sh` passed (QUICK 526/526 in 29.6 s, all 30 feature suites in 69 s).
