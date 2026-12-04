### H278 — The merge gate runs the tests covering what the change touches (P98)

Author: Claude (integrator) | Date: 2026-12-03 | Status: queued (after H271) | For: small

Completes: T225

References: P98 (William, 2026-12-03: "the merge only requires the features it touches"; replaces P18 and P94),
G18, G19. H271 (the day gate without the full test, and the night batch that now runs the complete suite).

Today (2026-12-03, after H271 merges): tools/gate.sh runs `tools/quicktest.sh --full-features` (line 159 on main
today), so every merge runs the complete feature suite (~122 s wall, test_scenario.py alone 114 s) under
`NAPKIN_SCENARIO_DEEP=1`. Without `--full-features`, quicktest.sh already runs the dense set plus the tests covering
the changed files (tools/featuretest.sh `--dense`, from tests/test_coverage.json and tests/test_inventory.json), and
a changed file with no coverage mapping already brings in the full feature suite (tools/test_scope.py).

Reading path: tools/gate.sh `resolve_test_scope` and the quick-test stage; tools/quicktest.sh's argument loop;
tools/featuretest.sh `--dense` (how covering tests are picked and against which base); tools/test_scope.py
`changed_files`.

Touches: tools/gate.sh, tools/test_integrate.py (the gate's tests: what decides which app tests run stays tested),
CLAUDE.md (Tests section), docs/integrator.md (the gate's description), tools/README.md (the gate's line).

Request:
1. The day gate's quick stage runs the dense set plus the tests covering the files the branch changes against
   main's merge base (not the worktree's uncommitted diff only, so a merge sees the whole branch), not
   `--full-features`. A changed file with no coverage mapping still runs the full feature suite, as today.
2. `GATE_FULL=1` (or `--full`) still runs everything; the night batch (H271) uses it.
3. Drop `NAPKIN_SCENARIO_DEEP=1` from the day gate unless a deep scenario model covers a changed file; it stays in
   the night run. Say what it adds and what dropping it saves.
4. The gate's verdict line names what it ran ("dense + 4 covering", or "full: unmapped file X"), so a reviewer sees it.
5. Update CLAUDE.md's Tests section and docs/integrator.md to say P98 in one place each (the gate runs what the change
   touches; the night run runs everything; a night failure becomes the morning's first job).

Checks: tools/test_integrate.py covers the new selection (a branch changing one mapped worker file runs that file's
covering tests and not the full suite; an unmapped file runs the full suite; GATE_FULL=1 runs everything). Run the
gate on this branch and on one earlier merged job's branch (H276's) and put both verdict lines and times in the result.

Result line: the gate's time before and after for a one-file worker change; what it ran.

Brief effort: files_read=4 questions=0 revisions=0 full=false
Kind: tooling
