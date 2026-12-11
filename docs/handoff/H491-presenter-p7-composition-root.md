### H491 — Window cleanup 4, P7: presenter.gd becomes the composition root, its forwarders retire

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: queued (after H490, H479) | For: medium

Kind: refactor
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: T333 (William: "carry on with the migration"); H480 (`docs/proposals/presenter-split.md`: its row for this job and "What to keep
together"); H457–H459 (3a/3b's method); H264, 1a (order); G01.

Reading path: `docs/proposals/presenter-split.md` (this job's row, "What to keep together") → `viewport/presenter.gd` (the group named) →
`python3 tools/dependency_map.py callers viewport/presenter.gd:<name>`.

Touches: viewport/presenter.gd, viewport/main.gd, viewport/tool_context.gd, viewport/test_tool_context.gd

Request:
1. presenter.gd keeps the render kit (`lines`, `tri_mesh`, collisions), `face_highlight` and `mirror_preview`. Retire
   the forwarders P1–P6 left: callers and tests name the owners (3c's method: one owner at a time, no mass rename).
   Callers outside Touches: list them first and ask with `job.py wait --scope`.
2. Move code unchanged; leave a one-line forwarder for each public name that moved.

What can fail:
- The quick gate and the six recorded suites match the claiming commit (Move and Mirror reference differences exist
  already: compare with the claiming commit).
- presenter.gd's public names still work (one-line forwarders; P7 retires them); no behaviour changes.

Result line: lines moved, presenter.gd lines before and after.
