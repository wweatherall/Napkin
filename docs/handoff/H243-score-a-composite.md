### H243 — T193: mutate.py scores a candidate test against what a group of tests caught

Author: Claude (integrator) | Date: 2026-11-30 | Status: open | For: either

References: T193 (draft: docs/proposals/T193-score-a-composite.md, read it first; its "Rules for the composite
jobs" bind T194-T196), docs/proposals/dense-tests.md, T188. William, 2026-11-30: "reduces it down to one
composite test. Then tests it for bug coverage."

Reading path: the draft; tools/mutate.py (`run_mutant`, `ensure_clean`, how lanes and TESTDIR are set, the
results row shape); tools/test_mutate.py (its temp-repo fixtures); scratch/mutation/results.jsonl in the main
checkout (8,464 rows, read-only: copy it, never write it).

Touches: tools/mutate.py, tools/test_mutate.py.

Request: the draft's three changes. The scoring reruns only the target mutants (P44: that's what makes a
composite measurable in minutes; a full run defeats it).

FreeCAD first: not a FreeCAD feature; skip.

Checks: the draft's, each named; the existing mutate tests pass.

What can fail: results.jsonl missing or from an older mutate version (refuse with the reason); a target
mutant's source line changed since the run (its digest no longer matches: report it as stale, don't score it);
a candidate that leaves a lane changed (ensure_clean already resets and records it).
