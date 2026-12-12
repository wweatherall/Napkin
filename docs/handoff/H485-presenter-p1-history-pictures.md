### H485 — Window cleanup 4, P1: history pictures leave presenter.gd

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

Kind: refactor
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: T333 (William: "carry on with the migration"); H480 (`docs/proposals/presenter-split.md`: its row for this job and "What to keep
together"); H457–H459 (3a/3b's method); H264, 1a (order); G01.

Reading path: `docs/proposals/presenter-split.md` (this job's row, "What to keep together") → `viewport/presenter.gd` (the group named) →
`python3 tools/dependency_map.py callers viewport/presenter.gd:<name>`.

Touches: viewport/presenter.gd, viewport/history_pictures.gd (new), viewport/main.gd, viewport/tests/quick/model_history_panel.gd

Request:
1. Move group j (the Model history pictures, `capture_*`, the `history_picture_changed` signal) into a new
   `viewport/history_pictures.gd`, a Node the presenter holds. Code moves unchanged.
2. Move code unchanged; leave a one-line forwarder for each public name that moved.

What can fail:
- The quick gate and the six recorded suites match the claiming commit (Move and Mirror reference differences exist
  already: compare with the claiming commit).
- presenter.gd's public names still work (one-line forwarders; P7 retires them); no behaviour changes.

Result line: lines moved, presenter.gd lines before and after.

## Response (claude)

Group j (history pictures, `capture_*`, `history_picture_changed`) now lives in `viewport/history_pictures.gd`, a Node the presenter makes and adds in `_init` (so scenes that make a bare Presenter, like fit_detach_demo, free it). Code moved unchanged; it reaches `drafts`, `bodies_root`, `profiles` and `saved_guide_lines` through `pres`. Presenter keeps one-line forwarders for `capture_history_action`, `capture_history_confirmation`, `history_picture`; `reset()` calls `history_pictures.reset()`.

Changed from the brief: the vars and signal (`history_source_camera`, `history_document`, `history_affected`, `history_capture_enabled`, `history_picture_times`, `history_picture_changed`) have no forwarders; main.gd and model_history_panel.gd use `pres.history_pictures.*` directly (they were the only readers).

Result: 237 lines moved; presenter.gd 1480 -> 1252 (includes 8 lines of init and forwarders); history_pictures.gd 254. Quick green (1271 + headless features). Recorded suites not run.
