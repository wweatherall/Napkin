### H271 — T173: by day the GUI tests are one short burst; the full suites and mutation run at night

Author: Claude (integrator) | Date: 2026-11-30 | Status: queued (after H267, H269) | For: either

Completes: T173

References: P94 (William, 2026-11-30: "It's more the gui tests that are the issue. They take over the screen one
after another. If they were just 10-20 seconds and done and gone it would be a lot better." Mutation and full tests
run at night in batches; no test is dropped). P18 (the gate is quick then full; P94 replaces it once the night run
works: the integrator marks P18 Superseded at merge). T171/T188 (the kill matrix, the dense set). G15.

Today (2026-11-30): a merge (tools/gate.sh) runs tools/quicktest.sh --full-features (3 Godot windows side by side,
`QUICK_LANES` in viewport/tests/quick_runner.gd, ~32 s), then tools/fulltest.sh --gate-ui-only: 4 lanes, each
running 3 recorded suites one after another (`LANES` in fulltest.sh), so about 15 windows appear in a row. Every
worker's quick test after each change opens the same 3 windows. The feature tests (no window) start every test file
at once (tools/featuretest.sh, ~45 processes, many of them freecadcmd, on an 8-core Mac).

Reading path: tools/gate.sh (the whole flow); tools/quicktest.sh `viewport_tests`; tools/fulltest.sh `lane`,
`viewport_suites`; viewport/tests/quick_runner.gd `QUICK_LANES` and how a test run opens its window (search for
`--quicktest` in viewport/); tools/featuretest.sh (the launch loop); tools/mutate.py and the GDScript mutator's
command line (H219); tools/startup.py (where the brief prints board state).

Touches: tools/gate.sh, tools/quicktest.sh, tools/fulltest.sh, tools/featuretest.sh, viewport/tests/quick_runner.gd,
viewport/tests/ (the test-mode window setup, if it lives there), tools/RUN_THE_NIGHT_TESTS.sh (new),
tools/night_tests.plist (new), tools/startup.py (one line: last night's verdict), tools/README.md, CLAUDE.md
(Tests section), docs/integrator.md (the gate's description).

Request:
1. Day gate = what's most useful, with one window burst. tools/gate.sh runs the parse check, the complete feature
   suite (no window) and the quick viewport lanes; no recorded suites. The windows appear once, together, and close
   together, in 10-20 s of screen time if you can get there (say what the burst measures before and after; if
   20 s can't be reached without dropping checks, say what it would take, don't drop any).
2. The windows stop taking over the screen where Godot allows it: try, in this order, and say what worked:
   not taking focus (no activation; Godot's no-focus window flag in test mode), opening small and out of the way,
   or `--headless` for any lane whose checks read no pixels. A check that needs pixels keeps a real window. The
   point is that William can keep typing in another app while it runs.
3. Feature tests gentler: run them at macOS background priority (`taskpolicy -b` or `nice`) with at most
   `FEATURE_JOBS` at once (a tunable, start at the core count minus 2), so the Mac stays usable; say the gate's
   time before and after.
4. Night batch: tools/RUN_THE_NIGHT_TESTS.sh runs, on a fresh worktree of origin/main, the full gate as today
   (GATE_FULL=1, recorded suites included), then the worker and GDScript mutators for the rest of a time budget
   (`NIGHT_BUDGET_MINUTES`, start at 240; they resume, so each night adds mutants). It appends one JSON line per
   night to `.git/napkin-night.jsonl` (date, main's commit, verdict, failing checks, mutants added) and, on a
   failure, the commits merged since the last passing night. tools/night_tests.plist is a launchd agent that runs it
   at 01:30; William installs it himself (write the one command in tools/README.md; don't install it). The start-up
   brief prints last night's line, so the integrator turns a failure into a job.
5. Workers' quick test (tools/quicktest.sh) gets the same burst and gentleness, since it's what opens windows most
   often during the day.

Checks: no new tests (G15: these are our workflow tools), except keep tools/test_featuretest.py passing and add a
case there for the `FEATURE_JOBS` limit, since what decides which app tests run stays tested. Run the day gate once
on your branch and the night script once with `NIGHT_BUDGET_MINUTES=5`; put both outputs' last lines in the result.

Result line: the burst's screen time and the gate's total before and after; what kept the windows out of the way;
the night run's line.

Brief effort: files_read=5 questions=2 revisions=0 full=false
Kind: tooling
