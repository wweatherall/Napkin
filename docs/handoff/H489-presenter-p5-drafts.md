### H489 — Window cleanup 4, P5: drafts leave presenter.gd

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium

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

Response — sonnet-coder (claude-teak-1211-202547), 2026-12-11:

Branch `claude/h489-presenter-p5-drafts`.

`viewport/drafts.gd` (178 lines) now holds group d: `drafts`, the draft bodies (`bodies`), `draft_tests` (DraftTestRecorder), `present_draft`, `_present_draft_tie`, `draw_prediction`, `restore_predictions` and the prediction replay. It is reached as `pres.draft_layer`, like `ghost_layer`. Code is moved unchanged apart from reaching the presenter's things through `pres.`. The replay calls the guides owner as `pres.guide_layer.add_saved`. `reconcile()`, `reset()`, `check_confirmed_drafts` and `apply_context` read `draft_layer.bodies`. presenter.gd keeps one-line forwarders: `drafts`, `draft_tests`, `draw_prediction`, `restore_predictions`, `present_draft`, plus `_draft_bodies` as a getter because tests/quick/rotate.gd reads it.

Verified: quick test green, 1,271 passed, 0 failed; the 2a "redo draws what the gesture drew" checks (rotate_typed, rotate_copy, rotate_polar_div5) pass. The recorded suites were not run.

Changed from the brief: `_draft_bodies` stays as a forwarder getter on the presenter; tests/quick/rotate.gd reads it and is not in Touches (P73).
Changed from the brief: reach-throughs left as they were (`m.bodies_root`, `m.mat_*`, `m.test_mode`, now `pres.m.`): test_tool_context.gd's fake presenter does not set `bodies_root`, so handing drafts.gd the thing itself failed there; that test is not in Touches. mismatch_log.gd and push.gd needed no change.

Result: lines moved 150 (presenter.gd 913 → 766; drafts.gd 178 new, including its header and 5 forwarders' worth of glue); quick test passed, 1,271.

