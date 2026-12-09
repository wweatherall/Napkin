### H404 — Trim the coder's start-up brief: what coders use, newest first, with times (T176)

Author: Claude (integrator) | Date: 2026-12-09 | Status: queued (after H402, H403) | For: small

Item: T176
Kind: workflow (start-up brief)
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: William's handwritten marks on the coder's round (docs/briefs/coder-round-full-markup.md, pp. 5-11) and
docs/proposals/T176-coder-round-review.md DOC-03..06, PER-03 (its Jobs item 1). Queued after the two jobs that also
change tools/startup.py.

Touches: tools/startup.py, tools/personal_space.py, tools/launch.py

Request: in the `--role worker` brief:
1. Recent commits with their time, newest first (p. 5: "timestamp & reverse chronological").
2. "This checkout: ... on main, clean" reworded so it's plain (p. 5: "this one is confusingly written").
3. Log and Journal newest first, the last 5 (p. 6).
4. Only the habits and tools a coder uses (the test scripts William ticked on p. 11: TEST_YOUR_CODE_FAST,
   TEST_YOUR_CODE_THOROUGHLY, TEST_WITHOUT_THE_APP, RUN_ONE_TEST; SUBMIT_JOB; the log and journal); drop the
   integrator's and the hopper's (pp. 9-11). The integrator's brief is unchanged.
5. The journal prompt also invites what they're looking forward to (p. 11), not only what they did.
Say in the response how many words the worker brief was and is. Checks: none beyond running
`python3 02_Habits/REMEMBER_WHO_YOU_ARE.py --role worker` (G15).
