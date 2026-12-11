### H445 — Tooling: feedback bundles show the camera and fold repeated input; a coder can withdraw a scope question

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: small

Kind: tooling
Brief effort: files_read=3 questions=0 revisions=0 full=true

References: H434's digest (entries from H430 and H432); G15 (workflow tools get no tests beyond use: the existing
`tools/test_read_williams_feedback.py` stays green).

Today: `tools/READ_WILLIAMS_FEEDBACK.py` prints a bundle's note, state and replay; the replay lists every wheel
step ("scrolled up at ..." dozens of times) and the state has no camera, so a view can't be reproduced. A coder who
asked a scope question (`job.py wait --scope`) and then found a way inside Touches can't take it back.

Reading path: `tools/READ_WILLIAMS_FEEDBACK.py` (State, Replay) → a bundle's `state.json` (what the camera fields are,
if any) → `viewport/feedback.gd` (what it writes) → `tools/job.py` (`wait`, the waiting state).

Touches: tools/READ_WILLIAMS_FEEDBACK.py, tools/test_read_williams_feedback.py,
viewport/feedback.gd, tools/job.py

Request:
1. State shows the camera (target, yaw, pitch, dist) so a coder can set the same view in a test; if the bundle
   doesn't record it, `feedback.gd` starts recording it.
2. Replay folds runs of the same kind of step ("scrolled up ×40 at (x,y)", "moved ×12 to (x,y)").
3. `job.py wait --withdraw` (or similar) takes back the coder's own open scope question and says so in the queue.

Checks:
- `python3 tools/test_read_williams_feedback.py`; `tools/TEST_YOUR_CODE_FAST.sh`.
