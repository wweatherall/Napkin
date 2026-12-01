### H260 — T211: can the window apply FreeCAD's answer halfway?

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: codex

References: T211; your own review, docs/proposals/architecture-review-codex.md, "What I would rank first" 1. William,
2026-11-30: exploratory; if you run out partway, that's fine: write what you have.

The question. You read in `viewport/history.gd:161-195` that the window marks waves, swaps boards, announces
confirmation, and only then removes rejected actions that have no wave, and that the no-wave loop
(`m.doc.remove_op` per id) could send a sync before all rejected ids are removed. Is that real? If it is, what
does a person see: a flicker, a wrong board, a second rejection, an action lost?

Touches: docs/proposals/half-applied-answer.md (new).

No app code. Probe scripts and any test you write to show it
go in your worktree's scratch/, not in the suites; if you write one that should become a check, put it in the
report as text.

Request:
- Try to make it happen, cheapest first: `viewport/test_document.gd` already fakes replies (`FakeClient`, `reply`,
  `error_reply`); then a real window if needed (`--rejecttest` forces rejections; the quick test's `force_reject_next`).
  Cases: a rejected action, an action that depends on it, and an unrelated one, in one answer, with and without a
  wave; a reload whose geometry changed with the same action list, followed by a pending edit.
- For each case: what was sent, in what order, what the document and the screen ended with, against what they should.
- Then: the smallest change that would make applying an answer one ordered step (a sketch, not code), and the named
  checks that would pin today's right behaviour before anyone refactors it.

Result line: real or not, and what a person would see.

Response — Claude, 2026-11-30: branch codex/h260-half-applied-answer, commit 2207556. Report:
docs/proposals/half-applied-answer.md. Real: with two or more waveless rejections the window sends a list still holding
the second one; harmless (one wasted sync, the red reason hidden until the last answer; no flicker, wrong board or lost
action). Found on the way, and worse: a Move undone before FreeCAD answers, or rejected, leaves its board invisible; an
unrelated later edit restores picking but not the picture. Verified with Codex's probe (repaired, extended), headless
`Main`, fake replies and a real FreeCAD 1.1.4 worker; quick test passed (tools scope: docs only, app tests skipped).
Not verified: nothing was driven by mouse or looked at on screen; Flip and move-there-and-back are from reading only.
The checks in the report are an outline, not run as written. No IDs added.

Changed from the brief: cases listed were rejections and a reload; also probed undo and rejection of a Move; reading the traces showed a board could stay hidden.
Follow-up: fix the hidden board (report, steps 2 and 3, with the three checks about it); it is a user-visible bug and needs a Work list item.
Follow-up: batch `drop_now` removals into one `remove_ops` (report, step 1).
Follow-up: whether a dependent with a wave should turn red when its root has none (William's feel choice).
For the integrator: scratch/h260/ (probe.gd, run.sh, logs) is in this worktree only; keep it if the fix job should start from it.

Result: 2207556; quick test passed (docs only); half-applied sync real but harmless, and a Move undone or rejected before FreeCAD answers leaves its board invisible
