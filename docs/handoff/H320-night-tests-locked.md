### H320 — Night tests run deep even with the screen locked, and say what they skipped

Author: Claude (integrator) | Date: 2026-12-06 | Status: answered | For: small

Item: T256

References: T256, P98 (the rest runs at night), the night record of 2026-12-01 ("skipped (screen locked)").

Today: tools/RUN_THE_NIGHT_TESTS.sh, with the screen locked, runs only parse + feature tests, without
NAPKIN_SCENARIO_DEEP, and records the night as "skipped". .git/napkin-night.jsonl has one line (2026-12-01): the
launchd agent isn't installed (installing it is William's; don't install it).

Reading path: tools/RUN_THE_NIGHT_TESTS.sh, tools/night_tests.plist, tools/gate.sh (GATE_DEEP), CLAUDE.md "Tests".

Touches: tools/RUN_THE_NIGHT_TESTS.sh, CLAUDE.md.

Request:
1. Locked: run parse plus the full feature tests with NAPKIN_SCENARIO_DEEP=1 (everything that needs no window),
   then the mutants as now.
2. Record a real verdict: "pass (windowed suites skipped: screen locked)" or "fail" with the failing checks, not
   "skipped".
3. At the end of the run, if launchd isn't running it (no XPC_SERVICE_NAME naming it, or no plist in
   ~/Library/LaunchAgents), print the one-line install command for William.

Checks: run it by hand with the screen-lock test forced (an env var for testing only, P02) and show the JSON line.

Result line: the locked run's time and verdict.

Kind: tools

Response: tools/RUN_THE_NIGHT_TESTS.sh locked path now runs parsecheck + featuretest.sh with NAPKIN_SCENARIO_DEEP=1;
verdict is "pass (windowed suites skipped: screen locked)" or "fail" (failing checks plus a note that windowed
suites were skipped); the launchd install line prints at the end unless XPC_SERVICE_NAME names the agent and the
plist is installed. NIGHT_FORCE_LOCKED=1 forces the locked path (testing only). CLAUDE.md "Tests" updated.
Changed from the brief: none.

Result: locked run (forced, NIGHT_BUDGET_MINUTES=1) took 465 s, verdict "pass (windowed suites skipped: screen locked)", JSON:
{"date": "2026-12-06", "commit": "57afa8e0306521167856ea7a711a6e1578883a10", "verdict": "pass (windowed suites skipped: screen locked)", "failing_checks": [], "mutants_added": 0}
(I removed that test line from .git/napkin-night.jsonl afterwards so it isn't taken for a real night.)
