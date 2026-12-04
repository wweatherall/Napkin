### H294 — Load-aware tests: waits scale with the machine's load

Author: Claude (integrator) | Date: 2026-12-04 | Status: answered | For: medium

Completes: T239

References: William, 2026-12-04: "The main issue I'm worried about is the test flakes. They cost time." and, on a
machine-wide test lock: "What about having the tests have timing and load awareness? Giving the agents one more thing
to manage isn't the solution." P98 (the gate), T218 (the gate reruns a failed feature test once, alone), H281 and
56a3291 (save check: a background-priority reopen took over 120 s at load ~20 on 8 cores; fixed by running it at
normal priority in the test).

Today (2026-12-04): the hopper now runs two jobs at a time (one per agent), and each worker's quick test opens six
Godot windows plus FreeCAD workers beside the gate, so the 8 cores often sit at a load of 13–22. The tests wait on fixed
times:
- tools/quicktest.sh stops the viewport run after 120 s ("QUICK FAIL the viewport run took over 120 s: stopped it":
  the most common gate failure, 3 of 32 verdicts in `.git/napkin-gate-verdicts.jsonl` since 2026-11-30);
- viewport/tests/harness.gd waits 20 s for a model to open (~line 220), 10 s for a Properties reply (~249) and for
  lengths (~293), 90 s for the worker (~327);
- worker tests: 54 fixed `timeout=` values in worker/test_*.py, worker/scenario/*.py and tools/test_*.py, most through
  `Window.wait` and helpers in worker/test_link.py;
- the follow-up "the second-click quick checks (`[rect]`, `[circle]`) flake under load: five sightings".

Reading path: tools/quicktest.sh (the 120 s watchdog), tools/TEST_WITHOUT_THE_APP.sh and tools/gate.sh (how runs start
and how the gate writes a verdict); viewport/tests/harness.gd (each wait); worker/test_link.py (`Window.wait`,
`start_worker`, `log_has`-style helpers); the second-click steps in viewport/tests/quick/rect.gd and circle.gd.

Touches: tools/quicktest.sh, tools/TEST_WITHOUT_THE_APP.sh, tools/gate.sh (the verdict line only),
tools/test_load_slack.py (new) or the helper's own check, viewport/tests/harness.gd, viewport/tests/quick/rect.gd,
viewport/tests/quick/circle.gd, worker/test_link.py, worker/test_save_check.py, and other test files only to route a
fixed timeout through the helper.

Request:
1. One slack factor per run: the 1-minute load divided by the core count, never below 1, at most 4 (say so if another
   cap fits better). The test scripts work it out once at the start and export it (`TEST_SLACK`); a test started on its
   own works it out itself. Nothing for a worker to set or know about: it happens on every run.
2. Every wait and deadline in the harness, `test_link.py` and the 120 s watchdog multiplies by it. On an idle machine
   the limits are today's, so a real hang still fails as fast as now.
3. When a deadline runs out, look at the load again: if the machine got busier since the start, extend once by the new
   factor before failing, so a spike partway through a run isn't a failure.
4. A check that asserts something took *at least* a time (save check's "not before the person has been idle") keeps
   its bound; only waits and upper limits scale.
5. The second-click flakes: find why they fail under load (frames, not seconds: a slow frame can split or join two
   clicks, or a double-click window measured in ms) and make them count what they mean (events or frames), not
   wall time. Say what it was.
6. The gate's verdict (and a quick test's failure line) records the load and the slack factor at the time, so a later
   look at `.git/napkin-gate-verdicts.jsonl` can tell a load failure from a real one.

Checks: on an idle machine the quick test's times are unchanged (within noise). Under load: run the quick test while
`tools/TEST_WITHOUT_THE_APP.sh` runs beside it (and a second quick test if the machine allows), three times, and
report failures before and after. The slack helper gets a small check (idle → 1, load at twice the cores → 2, high load
→ the cap). `tools/TEST_YOUR_CODE_FAST.sh` passes.

Result line: the slack factor's rule; the under-load runs' failures before and after; what the second-click flake was.

Brief effort: files_read=4 questions=0 revisions=0 full=false
Kind: tests

Response — Codex, 2026-12-04, on `codex/h294-load-aware-tests` at `3340aec`.

Sourced test runners export the start sample to their children. The factor is the one-minute load divided by logical cores, clamped to [1, 4]. A standalone test takes its own sample. An expiring upper limit can grow once to the budget computed with the new factor, measured from the original start. Minimum observation intervals, including the save check's 2.5 s assertion, keep their original bounds. The gate logs the load at start and at verdict with the start factor. A timed-out quick check logs its effective factor and the load when it fails.

Rectangle's archived 50 × 70 mm result was the midpoint of the two injected motion samples on the way to 100 × 150 mm. The second click consumes the last delivered preview, so buffered motion could leave it at the midpoint. The Circle failure showed the preceding 19.05 mm circle. Quick motion now flushes at each cursor position, and a tap submits both button edges together. A slow frame between separately injected edges could also cross the tool's 300 ms hold threshold.

Verification under load: three baseline runs from `fdbb9fc` and three completed comparisons after the socket fix passed all 568 quick viewport checks each and all concurrent feature checks. The eight-core machine's one-minute load at quick-test start was 28.47, 49.33 and 55.82 before, and 109.10, 175.01 and 175.93 after. The first comparison used the standard quick entry point. The last two paired its viewport-only option with the full feature suite to run one copy of the feature suite per trial. An earlier development run found a constructor-free socket fixture regression, since fixed. A different trial completed all viewport lanes before the 10-minute batch runner stopped its feature runs. This set did not reproduce the pre-existing second-click flake in the baseline.

The clean day gate at `3340aec` passed all selected features, with 568 viewport checks, 1,464 deep FreeCAD scenario checks and zero known failures. Its saved verdict has start load 180.63, finish load 76.90, and slack 4.000.

The four helper checks cover the factor, one extension, resuming a blocking wait and fixed observation windows. A simulated viewport watchdog spike from load 8 to 16 on eight cores took its budget from 120 s to 240 s and logged the effective factor.

With the concurrent test runs finished, the solo viewport lanes took 28.3 s on the baseline and 26.2 s on the patch, with starting loads of 12.50 and 13.65. Both passed 568 checks. The load stayed above eight through the 200 s idle sampling window.

IDs added: none. Open questions: none.

Changed from the brief: initialized the shared sample in `tools/gate.sh` alongside test directory setup so a gate and its child scripts, and direct invocations of those scripts, each agree on one factor.
Changed from the brief: `tools/test_integrate.py` and `tools/test_featuretest.py` copy the helper for the gate fixtures, and the integration fixture uses the new quick failure suffix.
Changed from the brief: the commit hook regenerated `docs/dependency-map.md` for the new imports.
Follow-up: measure viewport timings when the host starts at or below load 8. The helper checks verify the nominal factor of 1 and the unextended idle deadline.
Result: 3340aec; clean gate passed 568 viewport checks, 1,464 deep FreeCAD scenario checks and all selected features; waits use one-minute load divided by cores clamped to 1–4 with one possible extension; 0 of 3 loaded runs failed before and 0 of 3 after the socket fix; quick clicks flush buffered motion before the next click and deliver both button edges together.
