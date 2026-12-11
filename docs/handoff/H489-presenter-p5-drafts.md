### H489 — Window cleanup 4, P5: drafts leave presenter.gd

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: queued (after H488) | For: medium

Kind: refactor
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: T333 (William: "carry on with the migration"); H480 (`docs/proposals/presenter-split.md`: its row for this job and "What to keep
together"); H457–H459 (3a/3b's method); H264, 1a (order); G01.

Reading path: `docs/proposals/presenter-split.md` (this job's row, "What to keep together") → `viewport/presenter.gd` (the group named) →
`python3 tools/dependency_map.py callers viewport/presenter.gd:<name>`.

Touches: viewport/presenter.gd, viewport/drafts.gd (new), viewport/mismatch_log.gd, viewport/tests/quick/push.gd

Request:
1. Move group d (`drafts`, `_draft_bodies` exposed as `bodies`, `draft_tests`, `present_draft`, ties for drafts) to a new
   `viewport/drafts.gd`; `reconcile()` reads `drafts.bodies`. Prediction replay (`restore_predictions`) moves here and
   calls the guides owner (P2). 2a's "redo draws what the gesture drew" checks must still pass.
2. Move code unchanged; leave a one-line forwarder for each public name that moved.

What can fail:
- The quick gate and the six recorded suites match the claiming commit (Move and Mirror reference differences exist
  already: compare with the claiming commit).
- presenter.gd's public names still work (one-line forwarders; P7 retires them); no behaviour changes.

Result line: lines moved, presenter.gd lines before and after.
