# Gemini instructions for Napkin

Follow [AGENTS.md](AGENTS.md) (written for Codex; every rule applies to you) with these differences:

- "Check the board": follow [BOARD.md](BOARD.md) with `--as gemini` (your branch: `gemini/<id>-<slug>`). Take
  only jobs whose For is `either` or `gemini`.
- Taking a job: run `python3 tools/GET_A_JOB.py --as gemini` with no `--session` flag — `job.py` automatically uses
  `ANTIGRAVITY_CONVERSATION_ID` (collision-proof for parallel workers). Only in environments without
  `ANTIGRAVITY_CONVERSATION_ID` (or for `HOLD_THE_INTEGRATOR_LOCK.py`), pass a manual session name like
  `gemini-<a short word>-<MMDD-HHMM>` (e.g. `gemini-juniper-1123-0705`), the same for the whole session.
- Nothing notifies Claude or Codex: when your job is done (`python3 tools/SUBMIT_JOB.py`), tell William.
- Follow [AGENTS.md](AGENTS.md) when asking a question. Use `job.py wait --scope` for the integrator and
  plain `job.py wait` for William (real blockers only). Run it in the foreground and stay with it: a background task finishing doesn't wake you, so H393 and H394
  sat idle after their answers came (2026-12-09). If it ends with "no answer yet", run it again. Quote the answer in
  your response.
