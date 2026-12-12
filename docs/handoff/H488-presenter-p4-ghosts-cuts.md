### H488 — Window cleanup 4, P4: ghosts and cuts leave presenter.gd

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

Kind: refactor
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: T333 (William: "carry on with the migration"); H480 (`docs/proposals/presenter-split.md`: its row for this job and "What to keep
together"); H457–H459 (3a/3b's method); H264, 1a (order); G01.

Reading path: `docs/proposals/presenter-split.md` (this job's row, "What to keep together") → `viewport/presenter.gd` (the group named) →
`python3 tools/dependency_map.py callers viewport/presenter.gd:<name>`.

Touches: viewport/presenter.gd, viewport/ghosts.gd (new), viewport/cuts.gd (new)

Request:
1. Move group g (ghosts) to a new `viewport/ghosts.gd` and group h (`body_cuts`, `body_fillets`, `cut_at`, `cut_tris`) to
   `viewport/cuts.gd`. `show_answer` and `show_state` still call them at the same point. Readers of `body_cuts` /
   `body_fillets` (tools, tests): find them with `callers` and ask with `job.py wait --scope` if they must change.
2. Move code unchanged; leave a one-line forwarder for each public name that moved.

What can fail:
- The quick gate and the six recorded suites match the claiming commit (Move and Mirror reference differences exist
  already: compare with the claiming commit).
- presenter.gd's public names still work (one-line forwarders; P7 retires them); no behaviour changes.

Result line: lines moved, presenter.gd lines before and after.

**Response (2026-12-11, claude-larch-1211-193231, claude/h488-presenter-p4-ghosts-cuts):** Group g now lives in `viewport/ghosts.gd` (73 lines, a plain object `pres.ghost_layer`, like Profiles) and group h in `viewport/cuts.gd` (50 lines, `pres.cuts`). `show_answer` and `show_state` call `_load_cuts` and `show_ghosts` at the same points; presenter.gd keeps one-line forwarders (`show_ghosts`, `cut_at`, `cut_tris`, `_load_cuts`, static `_box_tris`) and get/set properties for `ghosts`, `body_cuts`, `body_fillets`. No reader (tool_context, tests) changed.

Changed from the brief: `_box_tris` and `_load_cuts` became public (`box_tris`, `load_cuts`) in cuts.gd because the presenter now calls them across objects; ghosts.gd's `sel`, `lines`, `add_child`, `M2G_BASIS`, `LINE_PX` go through `pres.`. The `m.x.y` lines in presenter.gd were not touched. The six recorded suites were not run.
Follow-up: P7 retires the forwarders.
Result: quick green (1271); 123 lines moved (73 + 50, with headers; 108 deleted from presenter.gd), presenter.gd 1003 -> 913.
