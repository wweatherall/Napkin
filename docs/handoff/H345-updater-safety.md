### H345 — The old-file updater never touches William's real files from a test

Author: Claude (integrator) | Date: 2026-12-07 | Status: queued (after H336) | For: small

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
