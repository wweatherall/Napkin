### H593 — Make rectangle and circle second clicks deterministic under load (T277)

Author: cedar | Date: 2026-12-15 | Status: open | For: large, gemini
Kind: investigation
Item: T277
References: T277, P98, P07
Brief effort: files_read=4 questions=0 revisions=0 full=true

Today (2026-12-15): Five prior flaky reports. The rect quick check uses _press twice with a move between them. The circle expects radius 30. A rerun can hide the cause.
Reading path: viewport/tests/quick/rect.gd and circle.gd, viewport/tests/harness.gd _press, _button and _drag_to, then event handling and tools/quicktest.sh.
Touches: viewport/tests/quick/rect.gd, viewport/tests/quick/circle.gd, viewport/tests/harness.gd

Request:
- Reproduce with repeated isolated and combined runs and controlled frame delays. Distinguish lost input, double-click timing, stale model state and premature assertions. If app behaviour is implicated, capture a deterministic regression and report the boundary before changing it.
- Fix demonstrated harness races with bounded observable readiness. Preserve first click creating nothing, second click creating exactly one accurate shape, press-drag-release and real double clicks. No arbitrary sleeps, retries, relaxed tolerances or removed checks.

Checks: Repeat both sections at least ten times under normal and delayed frames. Report first-run failures and counts separately. Run the quick suite. Run python3 tools/job.py test. Report before/after evidence and remaining limits in the response.
