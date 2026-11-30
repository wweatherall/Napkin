### H252 — T202: main.gd's 22 test-mode flags become one suite name

Author: Claude (integrator) | Date: 2026-11-30 | Status: open | For: either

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
