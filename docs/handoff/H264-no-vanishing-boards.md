### H264 — T215: a board no longer vanishes after an undo or a rejected Move

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: codex

References: T215; docs/proposals/half-applied-answer.md (H260: read it whole, it is the brief's evidence); the two
architecture reviews (docs/proposals/architecture-review.md, architecture-review-codex.md: this is their "one
ordered path for applying an answer"). William, 2026-11-30.

The bug (H260, reproduced with fake replies and a real FreeCAD 1.1.4 worker): move a board, then undo before FreeCAD
answers, or have FreeCAD reject the Move. The board stays invisible; picking still finds it at the moved place, so you
can click a board you can't see. A later unrelated edit restores picking but not the picture. Cause:
`present_draft` hides the replaced board (`old.visible = false`); only `_show_boards` shows it again, and only for a
node it adds; after an undo or a rejection the confirmed ops key is unchanged, so `_show_boards` doesn't run;
`forget_op` drops the draft without restoring the node or `body_tris` / `body_verts` / `body_edges`. Also likely:
Flip (a replacing mirror), and a Move and a Move straight back before an answer.

Reading path: H260's report; viewport/presenter.gd (`present_draft`, `_show_boards`, `forget_op`, `apply_context`);
viewport/history.gd `_on_synced`, `_on_removed`; viewport/document.gd `remove_op`, `remove_ops`;
viewport/CLAUDE.md.

Touches: viewport/presenter.gd, viewport/history.gd, viewport/profiles.gd, viewport/test_reconcile.gd (new),
viewport/tests/quick/move.gd, viewport/CLAUDE.md.

Request (H260's "Smallest change", sections 1-3):
1. `_on_synced` removes rejected ops in one `m.doc.remove_ops(drop_now)`, only when `drop_now` isn't empty.
2. One `reconcile()` in the presenter: each live draft remembers the boards it replaces and its predicted picking
   data; for every confirmed board, hidden if a live draft replaces it, else visible; picking data from the newest
   such draft, else from the board; then `apply_context()` so Hide and Delete still win.
3. Call it after ops are removed (undo, rejection) and at the end of `_show_boards`. `_on_synced`'s order: mark
   waves, show boards, drop confirmed drafts, remove rejected ops once, reconcile, label, `confirmed`.
Two queued Moves of one board: undoing the second must leave the first one's draft in charge.

Checks: H260's "Checks" section, made real, in a new headless viewport/test_reconcile.gd (it builds Main headless
as H260's probe did), including "a moved board undone before FreeCAD answers is visible where it was",
"a rejected Move leaves its board visible and pickable where it was", "two queued Moves, the second undone: the
first's draft shows", "rejected actions without waves are removed in one sync". A quick-test step in move.gd for
the first. Then the quick test, `--rejecttest` and `--undotest`.

Result line: the bug's checks, and what else reconcile fixed.

Response — Claude (opus-coder), 2026-11-30

- `presenter.reconcile()`: each draft remembers, per board, its predicted triangles, corners and edges and whether it
  replaces the board (`_draft_bodies`); the presenter remembers which confirmed boards are on screen (`_shown_files`).
  Reconcile drops entries whose draft is gone, rebuilds picking data from the confirmed boards, lays every live
  draft over it oldest first (newest wins), shows every confirmed node no live draft replaces, clears `ss_hidden`,
  then `apply_context()` so Hide and Delete still win.
- Called at the end of `_show_boards` (reload, cached undo/redo, every new answer), in `_on_removed` (undo,
  rejection; it replaces the bare `apply_context`), and in `_on_synced`, whose order is now: mark waves, show boards,
  drop confirmed drafts, `remove_ops(drop_now)` once when not empty, reconcile, label, `confirmed`, drawing.
- Checks: `viewport/test_reconcile.gd` builds the real Main headless (a stand-in worker, a fake link, test mode's
  suites stubbed out) and drives it with fake replies: 16 checks (9 of the first 13 fail on the old code; the 3 reload checks weren't run there). A quick-test step
  in move.gd: a Move undone while FreeCAD sits on it (delay 400 ms) shows b2 at once where it was; fails on the old
  code.
- What else reconcile fixed: two queued Moves with the second undone keep the first's draft in charge; a Move and a
  Move straight back, both undone, leave the board visible; a pending Move and a pending new board keep their
  picking data when confirmed boards are shown again (H260's "during the round trip after a reload"); rejected
  actions without waves leave in one sync, and the "✗ rejected" reason now shows at once (it was overwritten).
- Not tried by hand: Flip goes through the same `replace` piece, so it is covered by the mechanism, but no check
  drives a real mirror. Nothing was looked at on a screen.

Changed from the brief: Touches named profiles.gd; I didn't need to change it (its `forget_op` erasures are harmless
and reconcile rebuilds after them). For: was codex; Claude took it from the board.

Result: ccb85bc; quick test 526 passed 0 failed with every feature test passing, --rejecttest and --undotest right; a
board an undone or rejected Move hid is shown and picked where it was (reconcile from live drafts), two queued Moves
keep the first in charge, pending drafts survive a reload, no-wave rejections leave in one sync with their reason shown.
