### H633 — test_inventory.py --coverage: faster, and never silently endless (T288)

Author: opus-integrator | Date: 2026-12-18 | Status: open | For: small
Kind: fix
Item: T288
Completes: T288
References: T288

Today (2026-12-18): `tools/test_inventory.py --coverage` (run_coverage_tests, line_trace.py) ran past 10 minutes in
H337, so that job renamed a moved test's coverage in tests/test_coverage.json by hand.
Touches: tools/test_inventory.py, tools/line_trace.py, tools/test_test_inventory.py

Request:
- Measure where the time goes (say in the response) and make the common case fast: refreshing coverage for only the
  tests a job added, moved or renamed (e.g. `--coverage <test file>...`) instead of every test.
- A run that goes past a time limit stops with a clear message naming the test it was on, rather than running on.
- Renaming or moving a test file keeps its recorded coverage under the new name without re-tracing.
- Tests in tools/test_test_inventory.py for the partial run, the time limit and the rename.
