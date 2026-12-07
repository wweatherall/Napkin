### H345 — The old-file updater never touches William's real files from a test

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: small

Completes: T270

References: G09, A59 (H336 retires the old layout and leans on the updater), P96.

Today: worker/update_old_files.py `DEFAULT_PATHS` (~31) is `("examples", "tests/reference", "04_Napkin_Drawings",
"models")`, and `update_paths()` with no paths uses it (~606). A test, a mutant (tools/mutate.py runs the updater's
tests with mutated code) or a stray call could rewrite William's drawings in 04_Napkin_Drawings. Separately, a
refused old-format op saved in a journal makes the whole file refuse to open (worker/session.py
`_check_no_legacy_ops`).

Touches: worker/update_old_files.py, tools/UPDATE_OLD_FILES.py, worker/test_update_old_files.py,
worker/test_op_contracts.py, worker/session.py.

Request:
1. No default paths in `update_paths`: only the command line (tools/UPDATE_OLD_FILES.py) may default, and only when
   run by a person (not under test: refuse when NAPKIN_TEST or the test runner's marker is set). Tests always pass
   temp copies.
2. A refused old-format op in a journal: open the file and mark just that op rejected (with the updater command in the
   note) rather than refusing the whole file, if that fits A44's journal rules; else say why not in the response.

Checks: a test that calling `update_paths()` with no paths raises; the existing updater tests pass on copies.

Result line: what now guards the real files.

Kind: bug

Response (Gemini, 2026-12-07):
1. Removed `DEFAULT_PATHS` from `worker/update_old_files.py`; `update_paths()` now raises `ValueError("update_paths requires explicit paths")` when `paths` is empty/None, and `update_old_files.main()` raises `SystemExit` when no path args are passed. Moved `DEFAULT_PATHS` into `tools/UPDATE_OLD_FILES.py`, which only supplies them when no positional path arguments are given AND none of `NAPKIN_TEST`, `NAPKIN_TEST_LANE`, `NAPKIN_TRACE_OUT`, or `NAPKIN_SCENARIO_DEEP` are set (otherwise exiting 2 with an error on stderr).
2. Updated `_check_no_legacy_ops(ops, dropped=(), statuses=None)` in `worker/session.py` (and its callers in `_open_existing` and `_file_ops`) so legacy ops with `status != "ok"` (already-refused ops that left nothing in the `.FCStd`) do not refuse the whole file; `_open_existing` keeps them in `self.applied` with `status="failed"` and `message=OLD_FILE_MSG` (which names `tools/UPDATE_OLD_FILES.py --partdesign`). Applied (`status == "ok"`) or dropped legacy ops still raise `OpError(OLD_FILE_MSG)`. This fits A44's single-file journal rules because failed ops already live in `NapkinJournal` (`ops` + `status`) without modifying the `.FCStd` geometry.
3. Added tests in `worker/test_update_old_files.py` (`update_paths()` / `update_paths([])` raising `ValueError`, `tools/UPDATE_OLD_FILES.py` refusing default paths under `NAPKIN_TEST=1` and `NAPKIN_TEST_LANE=1`, and succeeding with an explicit temp path under `NAPKIN_TEST=1`) and `worker/test_op_contracts.py` (opening a file with a refused legacy op, checking its status message, and dropping it via `sync`).
4. Ran `tools/TEST_YOUR_CODE_FAST.sh` (full scope): parse passed, viewport QUICK 682/682 in 51.2 s, and all 13 affected/dense feature suites passed (`UPDATE OLD FILES TESTS: 25 passed, 0 failed`, `OP CONTRACTS TESTS: 359 passed, 0 failed`, `SCENARIO TESTS: 729 passed, 0 failed` and `1050 passed, 0 failed`).

Result: `update_paths()` requires explicit paths (raising `ValueError` on empty/None), `tools/UPDATE_OLD_FILES.py` refuses default paths when `NAPKIN_TEST`, `NAPKIN_TEST_LANE`, `NAPKIN_TRACE_OUT`, or `NAPKIN_SCENARIO_DEEP` is set, and refused legacy ops in a journal open with `status="failed"` and `OLD_FILE_MSG` instead of refusing the whole file.
