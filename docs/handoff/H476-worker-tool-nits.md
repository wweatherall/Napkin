### H476 — Tooling: three small fixes from H472's digest

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

Kind: tooling
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: H472 (digest), H468, H469, H471, H474, H467; G15.

Touches: tools/job.py, BOARD.md, tools/test_integrate.py

Request:
1. `job.py mismatches` prints one line per record: action kind, worst bound difference against its tolerance, app
   commit; raw JSON only with `--raw`.
2. While `job.py run` or the quick test runs, it says which test is running and for how long when it has been
   quiet a minute (H474 stops a hung one; this says what was running before then).
3. BOARD.md: one line saying a change to a save/undo file widens the quick test to the full feature suite (over 10
   minutes: run it in the background).

What can fail:
- A mismatch log with two records prints two lines; `--raw` prints the JSON as now.

Checks: tools quick lane.

Result line: what each does now.

Response: Done. Mismatch summary reads the 0.01 mm tolerance from viewport/mismatch_log.gd (copied as a constant). The running note reuses H474's `running_note`, now preferring the test process over its runner.
Result: `job.py mismatches` prints one line per record (kind, worst bound difference vs 0.01 mm or the save differences, app commit), `--raw` keeps the JSON; `job.py run` and the quick test's stream print "still running/quiet for N min; in <test> for N min" each minute of silence; BOARD.md step 4 has the save/undo line. New check in test_integrate; quick green.
Changed from the brief: tools/job.py running_note picks the test process, not the oldest.
