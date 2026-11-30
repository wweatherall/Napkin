### H252 — T202: main.gd's 22 test-mode flags become one suite name

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: either

References: T202; the code probe review, docs/proposals/code-probe-review.md finding 5. William, 2026-11-30:
"make it happen". No behaviour a person sees changes.

Reading path: finding 5; viewport/main.gd `_ready` (both argument loops) and the `*_test` declarations;
viewport/tests.gd whole; viewport/CLAUDE.md (test modes). Find every reader of a flag with
`git grep -n "_test\b" viewport tools` before you start.

Touches: viewport/main.gd, viewport/tests.gd, viewport/CLAUDE.md, and the few files outside them that read a flag
(the review counts 2; list them in your response). Not tools/*.sh unless a flag's name on the command line has to
change, which it shouldn't: every `--<name>test` keeps working.

Request: keep one `var suite := ""`. One argument loop: any `--<name>test` sets `suite = name`, `test_mode` and
`fx_test`, exactly as each flag does today (check each one: some set more, e.g. `worker.lifecycle_test`; keep those
as they are). tests.gd runs the suite by its name instead of one `elif` per flag, and "is a quick-paced suite"
becomes a list, not the 8-flag `or`. Keep `quick_test`, `heavy_test`, `fast_test`, `true_latency` as derived
values if their readers want them. Merge the two argument loops (main.gd ~:226 and ~:267) into one.
H249 (File > Drawing) also edits main.gd, and lands before this: start from main after it merges.

Checks: tools/TEST_YOUR_CODE_THOROUGHLY.sh (every recorded and targeted suite must still start from its flag and
match tests/reference/), the quick test, and tools/CHECK_THE_SCRIPTS_PARSE.sh. Add one check in a viewport test:
"every --<name>test flag the scripts pass starts the suite of that name" (read the flags from tools/fulltest.sh and
tools/quicktest.sh).

Result line: lines before and after in main.gd and tests.gd, and the suites run.

**Response** — sonnet-coder (Claude Sonnet 5.5, session claude-ash-1130-174013), 2026-11-30. Branch
claude/h252-one-suite-name, commit 70dc534.

`--<name>test` now sets `m.suite`, `test_mode` and `fx_test`; tests.gd runs the suite of that name. The two argument
loops are one, `main.gd _read_args`, which returns `--port`'s number. 19 flag declarations are gone. Left of the
review's 22: `fx_test` (main.gd reads it to ignore the real pointer), `fast_test` (`--fast`, not a suite) and
`worker.lifecycle_test`. Outside readers, both now reading `m.suite`: viewport/history.gd (heavy),
viewport/tests/harness.gd (quick). No derived `*_test` values were kept; `true_latency` is unchanged. H249 was
already on main.

Verified: parse check; thorough test (recorded and targeted suites start from their flags and match
tests/reference/, features pass) on d9d0df9, the same viewport files as 70dc534; quick test on 70dc534 (QUICK 525
passed). New check viewport/test_suite_flags.gd: failed with a planted bug (suffix left on the name), passes
restored. By hand, headless: `--lifecycletest` restarts its worker as before; `--bogustest` exits with the error.
Not run: breath, fx, orbit, gesture, line, perf and heavy suites (no script passes their flags).

Changed from the brief: "is a quick-paced suite" 8-flag `or`; it is 11 flags and decides which suites leave 'New board' off, so the list is `NEW_BOARD_OFF`; named for what it does.
Changed from the brief: one check in a viewport test; it is a new headless file, viewport/test_suite_flags.gd; it calls main's argument reader with no window.
Changed from the brief: (not asked) an unknown `--<x>test` was ignored, and with the generic rule would have hung a test window; tests.gd now says so and quits with exit 1.
Follow-up: `worker.lifecycle_test` is still set, as the brief said, but nothing reads it now; it can be deleted.
Result: 70dc534; thorough and quick tests pass, new suite-flag check; main.gd 948 to 919 lines, tests.gd 53 to 43, suites run: facetest movetest mirrortest infertest holetest zfighttest undotest snaptest recttest shelltest jointest rejecttest quicktest lifecycletest
