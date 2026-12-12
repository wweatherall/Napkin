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
