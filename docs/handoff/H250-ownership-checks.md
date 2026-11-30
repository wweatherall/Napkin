### H250 — T200: serve.py's ownership rules get named checks

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: either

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

Response — Claude (sonnet-coder, claude-juniper-1130-155156), 2026-11-30:
Branch claude/h250-ownership-checks, stacked on H249's commits (main did not have them when the job was taken). Tests only: worker/test_serve.py (289 → about 550 lines) has 17 new checks, one per ownership rule, and one more for a bug they found. No app code.

**Bug found, not fixed: a window that dies can take the worker and other windows' unsaved work with it.** Inside freecadcmd, SIGPIPE is at its default (`signal.getsignal` gives 0, SIG_DFL), so a second write to a vanished window's socket kills the process. Reproduced every time: window A sends a sync and dies while it is being computed; the worker saves A's model, tries to tell A, and exits with -13. Window B's unsaved board is gone. The check is "a window that dies mid-request doesn't take the worker, or another window's unsaved work, with it". A likely fix is one line, `signal.signal(signal.SIGPIPE, signal.SIG_IGN)` at the start of `serve` (`send` already catches OSError); I haven't tried it. It needs a Work list item.

The rules, by check name:
- a window that quits while another stays saves only its own models, and the worker stays
- bye on an unsaved model saves it before another window can open it, and the worker hangs up
- a window that vanishes without bye has its model saved and freed for another window
- a window that moves to another model saves the one it left and frees it
- a window's leaving doesn't save a model it left earlier, now another window's
- every request for a model another window has is refused and changes nothing, inspect included
- inspecting a free model answers with its properties and takes the model for that window
- opening a waiting model again takes FreeCAD's file, and saving goes on with no copy aside
- after taking FreeCAD's version, the actions Napkin hadn't saved are never written over it
- Keep Napkin's writes over FreeCAD's save even with nothing unsaved, and keeps FreeCAD's aside
- a Keep Napkin's that can't save says why, and no autosave follows: the model goes on waiting
- a FreeCAD save that lands just before Napkin's autosave is not written over
- autosave waits for a quiet moment, counted from the last reply
- after a failed save, the next change is saved by itself
- a file touched but unchanged is not a FreeCAD save, and Napkin goes on saving
- a file still being written isn't reported until it holds still
- a worker stopping with no windows left tries a failed save once more first

Mutation score. Before is the recorded run of 2026-11-30 (serve.py at f23e98e, with test_serve, test_outside_save, test_model_units, test_length_protocol, test_generations): 112 mutants not caught in the ownership functions. I mapped them onto today's serve.py by unchanged lines (110 map; the two timer constants' lines changed) and ran only the new test_serve.py on them, after it passed in a clean detached tree: 57 caught (54 by a named check, 1 by a crash, 2 by the time limit), 53 survive.
Not caught, before → after: handle 50 → 17, serve loop 25 → 19 (of 23 mapped), outside 12 → 7, let_go 5 → 1, save_pending 4 → 1, session_for 4 → 2, release 3 → 0, claim 3 → 1, keep_both 3 → 3, hold 2 → 1, watch 1 → 1.
What survives, from reading the lines (not proven): socket setup and the recv size, wall_ms arithmetic, `return None` lines, `settling.pop` cleanups, the delay_ms test hook, the race in keep_both (FreeCAD writing while its file is copied aside), and set_units' revision number. None is a rule a new check claims.
Limit on the comparison: the recorded run did not include test_link_composite.py, and I did not rescore with it, so some of the 57 may already have been caught there.
`main` (the one-off replay) is left alone: H249 changed it.

Worth knowing:
- test_serve.py takes about 34 s now (12 s before): five more workers and real timer waits. tests/test_inventory.json still says 12 s, so mutate.py would give it a 36 s limit and could count a slow run as a kill. Regenerate the inventory before the next mutation run. I scored it as a plain command (180 s limit) for that reason.
- test_serve.py is not in tests/dense_set.json, so these checks run when coverage selects it and in the gate, not in every quick test.
- tests/known_failures.txt only excuses viewport "QUICK FAIL" lines; any feature-test failure fails the gate. So test_serve.py reads the list itself: a listed `[serve]` check that fails prints KNOWN and is not counted. Delete the line with the fix.

Changed from the brief: "Touches: worker/test_serve.py"; also tests/known_failures.txt; the brief asks for it when a check finds a bug.
Changed from the brief: "list it in tests/known_failures.txt"; test_serve.py also reads that list and does not count the listed check; the listing alone would have failed every gate.
Changed from the brief: "rerun the mutation score on serve.py's ownership functions"; rescored only the mutants the recorded run had not caught, with test_serve.py alone; the ones already caught stay caught by the unchanged checks, and each run costs about 35 s.
Result: 7c70b36; quick test passed (full scope, SERVE 51 passed 0 failed plus 1 known); 17 ownership rules with 17 named checks, and an 18th check for a real bug (a dying window kills the worker, unfixed, T200); uncaught ownership mutants 112 before, 53 of the 110 rescored after
