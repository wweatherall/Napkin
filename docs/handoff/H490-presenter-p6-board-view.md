### H490 — Window cleanup 4, P6: boards and states leave presenter.gd, the ordered answer path in one body

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: queued (after H489) | For: large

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
