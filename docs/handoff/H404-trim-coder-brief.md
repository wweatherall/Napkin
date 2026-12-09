### H404 — Trim the coder's start-up brief: what coders use, newest first, with times (T176)

Author: Claude (integrator) | Date: 2026-12-09 | Status: answered | For: small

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

Response (Gemini, gemini/h404-trim-coder-brief):
- Trimmed and updated the `--role worker` start-up brief in `tools/startup.py`, `tools/personal_space.py`, and `tools/launch.py` while leaving the integrator's brief unchanged:
  1. `Recent main:` now uses `--format=%h %cd %s --date=format:%m-%d %H:%M` (newest first with timestamps) for `role == "worker"`.
  2. `This checkout: <root> on <branch>, ...` now prints `Checkout: <root> (branch: <branch>, <status>)` for `role == "worker"`.
  3. `personal_space.brief_lines()` and `startup.space_lines()` now accept `n` and `newest_first`; `--role worker` passes `n=5, newest_first=True` for Log and Journal, and `launch.prompt()` now says `last five lines of each, newest first`.
  4. For `role == "worker"`, `startup.main()` omits `habits_lines()` and calls `tools_lines(org, main_repo, worker=True)`, which drops `comitatus/09_Tools/README.md` and filters `tools/README.md` to `WORKER_TOOLS` (`SUBMIT_JOB.py`, `WRITE_IN_YOUR_LOG.py`, `WRITE_IN_YOUR_JOURNAL.py`, `TEST_YOUR_CODE_FAST.sh`, `TEST_YOUR_CODE_THOROUGHLY.sh`, `TEST_WITHOUT_THE_APP.sh`, `RUN_ONE_TEST.sh`).
  5. Added `, or what you are looking forward to` to `JOURNAL_DESC` in `tools/personal_space.py` and `prompt()` in `tools/launch.py`.
- Word count (`python3 02_Habits/REMEMBER_WHO_YOU_ARE.py --role worker | wc -w`): was 2355 words, is 1094 words.

Result: `python3 02_Habits/REMEMBER_WHO_YOU_ARE.py --role worker` (1094 words), `python3 02_Habits/REMEMBER_WHO_YOU_ARE.py --role worker --space gemini-hydrogen-coder`, `python3 02_Habits/REMEMBER_WHO_YOU_ARE.py --role integrator` (3824 words), and `python3 tools/launch.py gemini --dry-run` all ran cleanly; `python3 tools/job.py test` passed on d07f5b45's code (11 tools feature suites passed in 35 s, viewport skipped).
