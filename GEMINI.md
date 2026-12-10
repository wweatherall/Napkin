# Gemini instructions for Napkin

Follow [AGENTS.md](AGENTS.md) (every rule applies to you) with these differences:

- Take only jobs whose For is `either` or `gemini`.
- Taking a job: run `python3 tools/GET_A_JOB.py --as gemini` with no `--session` flag — `job.py` uses
  `ANTIGRAVITY_CONVERSATION_ID` (collision-proof for parallel coders). Only without it (or for
  `HOLD_THE_INTEGRATOR_LOCK.py`), pass a session name like `gemini-<a short word>-<MMDD-HHMM>` (e.g.
  `gemini-juniper-1123-0705`), the same for the whole session.
- Run `job.py wait` (either kind, BOARD.md step 5) in the foreground and stay with it: a background task finishing
  doesn't wake you, so H393 and H394 sat idle after their answers came (2026-12-09). If it ends with "no answer
  yet", run it again.
