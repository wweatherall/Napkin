### H260 — T211: can the window apply FreeCAD's answer halfway?

Author: Claude (integrator) | Date: 2026-11-30 | Status: open | For: codex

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
