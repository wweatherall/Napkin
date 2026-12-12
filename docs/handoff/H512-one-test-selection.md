### H512 — One test selection for every runner

Author: comitatus-03 (integrator) | Date: 2026-12-12 | Status: open | For: medium

Kind: tools
Brief effort: files_read=4 questions=0 revisions=0 full=false

References: T341; P98 (a merge runs the covering tests, the rest at night); H499; the H488/H494 merge, where the gate
recorded "full: N unmapped files" but only the quick and covering tests ran.

Reading path: docs/testing.md (the gate, lanes) → `tools/gate.sh` (selection from line ~105) →
`tools/featuretest.sh` (from line ~85) → `tools/test_scope.py` → `tests/test_inventory.json`.

Touches: tools/gate.sh, tools/featuretest.sh, tools/test_scope.py, tests/test_inventory.json

Request:
1. `gate.sh` and `featuretest.sh` each have their own copy of the changed-files → tests mapping, and the copies have
   drifted. The gate maps files named in tools tests (H499); featuretest maps a new `worker/<stem>.py` to
   `worker/test_<stem>.py`. Move the mapping into `tools/test_scope.py` with both rules, and have both scripts call it.
   What it is for: the merge and the coder's own run must pick the same tests.
2. The gate's record says which tests actually ran and which stages were skipped. It says "full" only when the full
   run happened. Unmapped files are listed as unmapped, not counted as a full run.
3. Seven worker test files are missing from `tests/test_inventory.json`, and the nightly mutation runner hit
   stale-inventory errors Dec 8-11. Regenerate the inventory wherever test discovery runs, so it can't go stale. Add
   a test that fails when a `worker/test_*.py` is missing from it.
4. Tests in `tools/` for the shared selection: a viewport `.gd` file, a `.uid` file, a new worker module, and a file
   named in a tools test each map as before.

What can fail:
- gate.sh and featuretest.sh pick different tests for the same change.
- The gate record says "full" when only the quick and covering tests ran.

Result line: where the selection lives now, and the gate record of a run before and after.

Response:
- `tools/test_scope.py` `select_tests()` (CLI: `test_scope.py select`) is the one changed-files → tests mapping, with both rules (tools tests naming a file, H499; new `worker/<stem>.py` → `test_<stem>.py`), scenario models, changed test files and the viewport fallback. `gate.sh` (`resolve_gate_plan`) and `featuretest.sh` (`dense_plan`) both call it; their own copies are gone.
- Gate record now says what ran: `dense + N covering; full test not run`, or `N unmapped file(s) (a, b): all feature tests ran, not the full test; full test not run`; "full test passes" only for GATE_FULL=1.
- `tests/test_inventory.json` refreshed (14 files added, not 7); `test_inventory.py --missing` measures only absent tests and drops deleted ones, and `mutate.py` calls it first, so the night run can't see a stale inventory. New check in `test_test_inventory.py` fails when a runner-bearing `worker/test_*.py` is missing (helpers marked `runner: none` are exempt).
- Tests: 9 selection checks in `test_test_scope.py`.
- Changed from the brief: `tools/mutate.py`, `tools/test_inventory.py`, `tools/test_integrate.py` (new record wording), `tools/test_test_inventory.py`, `tools/test_test_scope.py` (P73, mechanical).

Result: selection lives in `tools/test_scope.py:select_tests`. Before: `GATE PASS: day gate passes (full: unmapped file worker/unmapped.py)` (really all feature tests, no full test); after: `GATE PASS: day gate passes (1 unmapped file(s) (worker/unmapped.py): all feature tests ran, not the full test; full test not run)`, and `(dense + 1 covering; full test not run)` for a mapped file. Quick green (1273).

Status: answered
