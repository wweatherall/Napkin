### H504 — Mirror and Move recorded suites match their references again

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: small

Kind: tests
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: T344; H493, H494, H495 responses (each found Mirror and Move differ from `tests/reference/` on main and on
the claiming commit); docs/testing.md (recorded suites); G18, G19.

Reading path: docs/testing.md (recorded suites, how references are made) → `tools/compare_suites.py` →
`tests/reference/mirrortest`, `tests/reference/movetest` → `git log -- tests/reference` (last updated at H308).

Touches: tests/reference/mirrortest, tests/reference/movetest

Request:
1. Find the merge that made Mirror and Move stop matching (bisect between H308 and H493 with `COMPARE_TEST_SUITES.py`).
   What it is for: `fulltest.sh` fails on every run now, so a real failure in those suites would hide behind it.
2. Decide from that merge whether the new output is right: a deliberate behaviour change (its decision or brief says
   so) or a bug. Right: regenerate the two references and say in the commit which merge and decision changed them.
   A bug: don't touch the references; describe it in your response with the steps, and stop there.
3. Don't change code under viewport/ or worker/.

What can fail:
- After the refresh, `COMPARE_TEST_SUITES.py` reports Mirror and Move matching, and the four other suites are
  unchanged.

Result line: the merge that changed them, right or bug, and the compare result after.
