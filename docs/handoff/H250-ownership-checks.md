### H250 — T200: serve.py's ownership rules get named checks

Author: Claude (integrator) | Date: 2026-11-30 | Status: open | For: either

References: T200; the code probe review, docs/proposals/code-probe-review.md findings 18 and 4; W13 (one worker,
every window, one window per model). William, 2026-11-30: "test ownership on 6 as a job". This job adds tests
only: finding 4's refactor (one `owned()` helper instead of five copies) comes after it, in a later job.

Reading path: findings 4 and 18; worker/serve.py whole; worker/test_serve.py and worker/test_link.py (the
`Worker`/`Window` helpers); worker/test_link_composite.py's ownership section (it already copies some of
test_serve's checks).

Touches: worker/test_serve.py.

No app code. If test_serve.py would pass ~900 lines, put the new checks in a new worker/test_ownership.py instead. If a check finds a real bug, don't fix it: name the check, list it in tests/known_failures.txt with
T200, and say so in your response.

Request: the mutation run (the main checkout's scratch/mutation/results.jsonl, 2026-11-30; read it with
`python3 tools/kill_matrix.py --report`, serve.py section) shows these surviving or uncovered in serve.py:
`handle` 28 survivors and 22 uncovered, the `serve` loop 23 survivors, `let_go` 5 of 8, `outside` 8 survivors and
4 uncovered, and `main` (the one-off replay) 10 of 19. These are the paths that keep two windows from writing one
model. Read the survivors, work out which rule each would break, and write one named check per rule, worded as
the behaviour a person would notice. Examples: "a window that quits while another stays saves only its own
models", "bye on an unsaved model saves it before another window can open it", "an inspect from a second window is
refused the same way a sync is". Several survivors usually fall to one rule: count rules, not mutants.

Leave the one-off replay (`main`) alone if H249 (File > Drawing) is changing it: check main first.

Checks: the new checks pass on main. Then rerun the mutation score on serve.py's ownership functions with your
checks (`tools/mutate.py --score`, in the background; make sure the candidate passes on clean code first, since
a crashing candidate reads as killing everything) and give before and after.

Result line: how many rules, how many checks, and survivors before and after.
