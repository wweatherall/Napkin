### H445 — Tooling: a coder can withdraw their own scope question

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

Kind: tooling
Brief effort: files_read=3 questions=0 revisions=0 full=true

References: H434's digest (entries from H430 and H432); G15 (workflow tools get no tests beyond use: the existing
`tools/test_read_williams_feedback.py` stays green).

Today: `tools/READ_WILLIAMS_FEEDBACK.py` prints a bundle's note, state and replay; the replay lists every wheel
step ("scrolled up at ..." dozens of times) and the state has no camera, so a view can't be reproduced. A coder who
asked a scope question (`job.py wait --scope`) and then found a way inside Touches can't take it back.

Reading path: `tools/READ_WILLIAMS_FEEDBACK.py` (State, Replay) → a bundle's `state.json` (what the camera fields are,
if any) → `viewport/feedback.gd` (what it writes) → `tools/job.py` (`wait`, the waiting state).

Touches: tools/job.py

Request:
1. `job.py wait --withdraw` (or similar) takes back the coder's own open scope question and says so in the queue.
   (The camera and folded replay were done by H434's coder and are on main.)

Checks:
- `python3 tools/test_read_williams_feedback.py`; `tools/TEST_YOUR_CODE_FAST.sh`.

Response: `python3 tools/job.py wait --withdraw [--job <id>]` takes back the coder's own open question (scope or
William's). It clears the question, puts the job back to in progress (a beat), logs a `withdrawn` event, and the
background `job.py wait` sees no pending question and ends ("this wait has ended"). The queue (`job.py status` /
CHECK_THE_JOB_BOARD) shows `In progress (claude since HH:MM) (withdrew its scope question at HH:MM: <question>)`
until the coder asks again; the integrator's tick/watch no longer list it as waiting. Refused, with a reason, when
there's no open question. `job.py help` and the module docstring name it.
Changed from the brief: also withdraws a question to William (same mechanism; the brief named scope only).
Not done: BOARD.md step 5 (not in Touches) could mention `--withdraw` beside `wait --scope`; integrator's call.

Result: exercised against a scratch queue state: withdraw with nothing open refused; a scope wait in a thread ended
when withdrawn (returned False), state in progress, events waiting → withdrawn, status label as above; a new
question clears the note. test_read_williams_feedback 5/0; quick (tools-only) all green.
