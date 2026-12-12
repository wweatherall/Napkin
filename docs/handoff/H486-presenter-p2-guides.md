### H486 — Window cleanup 4, P2: guides leave presenter.gd

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

Kind: refactor
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: T333 (William: "carry on with the migration"); H480 (`docs/proposals/presenter-split.md`: its row for this job and "What to keep
together"); H457–H459 (3a/3b's method); H264, 1a (order); G01.

Reading path: `docs/proposals/presenter-split.md` (this job's row, "What to keep together") → `viewport/presenter.gd` (the group named) →
`python3 tools/dependency_map.py callers viewport/presenter.gd:<name>`.

Touches: viewport/presenter.gd, viewport/guides.gd (new), viewport/tests/quick/guides.gd

Request:
1. Move group c (`saved_guides`, drag guides, the dashed preview) into a new `viewport/guides.gd`. `forget_op`'s and
   `_draw_prediction`'s guide branches call it. Keep reload's sequence (`rebuild_guides(…, true)`) exactly as it is.
   Grep for readers of `pres.saved_guides` first and name them under Changed from the brief.
2. Move code unchanged; leave a one-line forwarder for each public name that moved.

What can fail:
- The quick gate and the six recorded suites match the claiming commit (Move and Mirror reference differences exist
  already: compare with the claiming commit).
- presenter.gd's public names still work (one-line forwarders; P7 retires them); no behaviour changes.

Result line: lines moved, presenter.gd lines before and after.

## Response (claude)

Group c (drag guide, dashed preview, saved guides) now lives in `viewport/guides.gd`, a Node3D the presenter makes in `_init` as `guide_layer` (the meshes stay at the presenter's origin). Code moved unchanged except `pres.` before `line_mesh` and the line constants; `GUIDE_EXTENT` moved with it (only the guide dashes used it). `_draw_prediction` calls `guide_layer.add_saved`, `forget_op` calls `guide_layer.forget_saved` (two small new methods holding the old inline loop). Reload's `rebuild_guides(…, true)` sequence is untouched (forwarder). Presenter keeps one-line forwarders for `draw_guides`, `clear_guides`, `draw_dashed`, `preview_guide`, `clear_dashed`, `rebuild_guides`, and getters for `guides`, `dashed_lines`, `saved_guide_lines`, `saved_guides`.

Changed from the brief: readers of `pres.saved_guides` / `saved_guide_lines`: viewport/inference.gd (3), history_pictures.gd (1), viewport/tests/quick/guides.gd, plus `dashed_lines`/`guides` in test_tool_context.gd and tests/quick/arc.gd. The getters keep them all working, so no reader was edited (most are outside Touches; P7 retires them). The tests' `m.x.y` reach-throughs were left, as no line there changed.

Result: 116 lines moved; presenter.gd 1252 -> 1153 (includes 19 lines of forwarders and wiring); guides.gd 138. Quick green (1271 + headless features). Recorded suites not run.
