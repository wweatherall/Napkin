### H280 — Log where the viewport's prediction and FreeCAD's answer disagree, for review with worker feedback

Author: Claude (integrator) | Date: 2026-12-03 | Status: queued (after H279) | For: large

Completes: T227

References: William, 2026-12-03: "Yes let's log mismatches and add them to the log to review with worker feedback."
G18 (the app checks its predictions against FreeCAD as it works), G01 (the draft appears at once; FreeCAD catches
up and the wave confirms it), P21 (prediction tests; this makes use check them too).

Today (2026-12-03): every action is drawn at once as a draft; FreeCAD's mesh replaces it when the sync reply lands
(viewport/document.gd, the confirmation wave W01-W09). Typed lengths are predicted by the viewport and computed by the
worker (`length`). Nothing compares the two answers outside tests (tests/length_cases.json, the scenario models).
Worker feedback lives in docs/worker-feedback.md; at 10 unread entries the hopper queues a digest job
(tools/job.py `unread_feedback`, `mark_digested_feedback`).

Reading path: viewport/document.gd (where a sync reply's meshes replace drafts); viewport/main.gd `on_sync_reply`;
the length request/reply path; tools/job.py lines ~1074-1400 (feedback parsing and the digest trigger).

Touches: viewport/document.gd (the draft-to-confirmed handover only), viewport/main.gd (`on_sync_reply` only), a new
viewport/mismatch_log.gd, tools/job.py (the feedback digest only), docs/integrator.md (one line).

Request:
1. When FreeCAD's answer replaces a draft, compare them: each board's bounding box (and volume if the draft has one)
   within a tolerance (a named tunable, start at 0.01 mm), and each typed length's predicted value against the
   worker's. A difference is a mismatch; agreement costs nothing visible (one comparison of numbers already on hand,
   no extra message, no wait).
2. Append each mismatch as one JSON line to `user://mismatches.jsonl`: time, model, the action (op id and kind),
   predicted, FreeCAD's answer, and the app's commit. Never interrupt the person; never block input.
3. The feedback digest reads the mismatch log beside docs/worker-feedback.md: new lines count toward the digest
   trigger and appear in the digest job's input, grouped by action kind, so each kind becomes a bug or a fixed
   prediction. Say where the digest finds the file (the app's user data folder on this Mac).
4. A way to see it by hand: `python3 tools/job.py mismatches` prints the unread lines.

Checks: one viewport check that a forced difference (a test hook, P02) writes one line, and that agreement writes
none. `tools/TEST_YOUR_CODE_FAST.sh` passes.

Result line: what is compared, the tolerance, where the log lives, how the digest picks it up.

Brief effort: files_read=5 questions=0 revisions=0 full=false
Kind: feature
