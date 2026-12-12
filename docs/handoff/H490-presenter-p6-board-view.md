### H490 — Window cleanup 4, P6: boards and states leave presenter.gd, the ordered answer path in one body

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: large

Kind: refactor
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: T333 (William: "carry on with the migration"); H480 (`docs/proposals/presenter-split.md`: its row for this job and "What to keep
together"); H457–H459 (3a/3b's method); H264, 1a (order); G01.

Reading path: `docs/proposals/presenter-split.md` (this job's row, "What to keep together") → `viewport/presenter.gd` (the group named) →
`python3 tools/dependency_map.py callers viewport/presenter.gd:<name>`.

Touches: viewport/presenter.gd, viewport/board_view.gd (new), viewport/document.gd, viewport/test_document.gd

Request:
1. Move groups e and f together to a new `viewport/board_view.gd`: `_boards`, `_shown_files`, `_states`, `show_answer`,
   `show_state`, `_show_boards`, `reconcile`, `apply_sync`, `apply_reload`, `on_removed`. The one ordered path
   (`apply_sync`, and `show_answer`'s inside order, as the plan lists them) stays in one function body. Eviction moves
   with `_states` and never deletes history. `_build_board`'s mesh file comment stays with it (worker/export.py).
   This is the risky one: add a check that pins the answer order before moving, and plant a reordering to see it fail.
2. Move code unchanged; leave a one-line forwarder for each public name that moved.

What can fail:
- The quick gate and the six recorded suites match the claiming commit (Move and Mirror reference differences exist
  already: compare with the claiming commit).
- presenter.gd's public names still work (one-line forwarders; P7 retires them); no behaviour changes.

Result line: lines moved, presenter.gd lines before and after.

Response — opus-coder (claude-maple-1211-210257), 2026-12-11:

Branch `claude/h490-presenter-p6-board-view`: 12a14cea (the order check, on the unmoved code), a3d2300d (the move).

`viewport/board_view.gd` (`pres.board_view`) holds groups e and f whole: the names in the brief plus their helpers
(`_build_board`, `_prepare_boards`, `_prepare_reload`, `_remember_state`, `_free_unused_boards`, `check_confirmed_drafts`),
`shown_key`, `predicted_undo`, `on_op_removed`, `on_history_selected`, `rebuild_history_drawings`. `apply_sync` and
`show_answer` are each still one body, and statement order is unchanged; only the reach to the presenter's things
(`pres.`) differs. `body_tris` / `body_verts` / `body_edges` and `stock_frames` stay on the presenter: drafts, tools and
tests read or write them there. `settle_sync_drafts` stays too (group i, a forwarder to profiles).

Order check: `test_reconcile.gd` `_answer_order` puts stand-ins that note each call in front of the presenter's
collaborators and compares the whole sequence for a sync (with a rejection that has no wave), an undo to a remembered
state, and a reload. It passed on the unmoved code, then on the moved code. Planted and seen to fail, one at a time:
`show_answer` and `settle_sync_drafts` swapped; `ties.apply_confirmed` and `_remember_state`; `load_cuts` and
`_show_boards`; `check_confirmed_drafts` and `show_answer`.

Verified: quick test 1,271 passed, 0 failed on a3d2300d; reconcile 31/0. The six recorded suites, run on the unmoved code
and on the moved code and compared with each other: all six same. Against `tests/reference`, mirrortest and movetest
(b11) differ in both, as the brief says.

Changed from the brief: Touches names test_document.gd; the order check is in viewport/test_reconcile.gd; it already builds the real Main and presenter with fake replies, and test_document.gd has no presenter.
Changed from the brief: document.gd not touched; its signals still go to the presenter's forwarders.
Changed from the brief: also edited viewport/CLAUDE.md, docs/protocol.md and worker/export.py's docstring (references to moved functions) and the generated docs/dependency-map.md (P73).
Changed from the brief: `_states` and `_state_lru` have getters on the presenter, though private; twelve quick sections clear them (P73). `_load_cuts` had no caller left and is gone.
Changed from the brief: `bodies_root` and the document are now taken from the presenter instead of through main; `pres.m.tools`, `.tool`, `.overlay`, `.overlay_lines` and `.test_mode` still reach through main, to keep the move unchanged.

Follow-up: for P7 (H491), the quick sections that clear `_states` and `_state_lru` by hand could call one `board_view` method.

Result: a3d2300d; quick 1,271 passed, six recorded suites same as the claiming commit; lines moved 250 (presenter.gd 766 → 538 lines, board_view.gd 275 new)
