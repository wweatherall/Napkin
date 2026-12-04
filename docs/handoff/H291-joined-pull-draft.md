### H291 — A joined pull's draft keeps the board's sides and outline until FreeCAD answers

Author: Claude (integrator) | Date: 2026-12-04 | Status: answered | For: medium

Completes: T236

References: H286's follow-up ("a joined pull's draft (now ⌥) hides the board's sides and outline until FreeCAD answers
(the wave on the confirmed board): probes/H286-face-pull-shots/before/plain_join_1_draft.png"), W01–W09 (the draft
and the confirmation wave), G01 (drafts appear at once).

Today (2026-12-04): in viewport/tools/push_tool.gd, while you pull with ⌥ (join into one solid, `push_pull`), the
draft builds its `wave` from `ctx.model.triangles(on)`, the confirmed board's own triangles (~line 562), and hands it
to `ctx.view.present_draft(op, pieces, wave)`. The board's sides and outline disappear until FreeCAD's mesh replaces
the draft. The default pull (a component, A49) and B (a new board) build the wave from the new piece only and don't
do it.

Reading path: viewport/tools/push_tool.gd (`commit_push` and the draft build ~lines 530–570); the view's
`present_draft` and how a draft hides or covers the confirmed mesh it is laid on (viewport/presenter.gd or the view
it calls).

Touches: viewport/tools/push_tool.gd, viewport/presenter.gd (only if the hiding happens there), viewport/main.gd (the
comment on `new_board` that still says pushing out joins by default, I04b, out of date since A49),
viewport/tests/quick/push.gd (a step).

Request: while a joined pull's draft is up, the board it joins keeps its sides and outline as it does for the default
pull; the wave still plays where it does today. Find what hides them (the wave laid over the confirmed board, or the
board hidden under its draft) and say which in the response. Also bring main.gd's `new_board` comment up to date
(A49: the default is a component; ⌥ joins).

Checks: a quick step: start a ⌥ pull off a board's face and, before FreeCAD answers, check the board's mesh and outline
are still visible. Before and after screenshots like H286's `plain_join_1_draft.png`. `tools/TEST_YOUR_CODE_FAST.sh`
passes.

Result line: what hid the sides; the before/after screenshot paths.

Brief effort: files_read=2 questions=0 revisions=0 full=false
Kind: bug

**Response (Gemini, 2026-12-04):**

What hid the sides and outline: **the wave laid over the confirmed board** (`waves.attach_wave` on `m.bodies_root`). `viewport/confirm_wave.gdshader` declares `render_mode cull_disabled, depth_prepass_alpha;` and writes `ALPHA = alpha;`. Even when `from_draft = 0.0` (so `alpha` is always `1.0`), writing `ALPHA` moves the confirmed board into Godot's transparent render pass without opaque depth writes in Compatibility (OpenGL): backfaces overwrite the side faces and the board mesh draws over its interior edge lines (`confirm_wave_lines.gdshader` uses `depth_draw_never`).

Fix:
- Added `viewport/confirm_wave_opaque.gdshader` (`render_mode cull_back;`, no `ALPHA` / `depth_prepass_alpha`, identical wave colour, noise/voronoi spots, timing, rejection ring, and roughness).
- Updated `viewport/waves.gd` (`attach_wave`) to use `WAVE_OPAQUE` when `not w["new"]` and keep `WAVE` for new-board drafts (`w["new"] == true`, which fade from `draft_alpha` to `1.0`).
- Updated `viewport/main.gd` to warm up `confirm_wave_opaque.gdshader` in `_warm_shaders()` and updated the `new_board` comment for A49 (`a shape pulled off a face makes a component (A49); ⌥ joins, B makes a separate board`).
- Added a quick test step in `viewport/tests/quick/push.gd` verifying that during a `⌥` joined pull's draft (before FreeCAD answers), `b1` and its `edges` remain visible and `b1` uses `confirm_wave_opaque.gdshader` while the wave plays.

Other actions that now keep their sides and outline during their `is_new = false` wave:
- Push/Pull on an existing board: pulling/pushing a board's own face (`push_pull`, `resize_stock`), cutting a pocket/hole (`push_pull` with `d < 0`), edge-fit push (`fit`), and `⌥` joined pull off a face.
- Move: moving or flipping/mirroring an existing board (non-copy), and moving/copying a cut or bump on an existing board.
- Outside-save reload (`viewport/save_prompts.gd`, `"reload:" + b["id"]`).

Scope answer from integrator (`job.py wait --scope`):
> Yes: add the opaque shader for waves on an existing board (not w['new']) and touch viewport/waves.gd. That path serves every wave laid on a confirmed board, not only the joined pull, so: keep the wave's look (colour, timing) the same as today in screenshots before and after, run tools/TEST_YOUR_CODE_THOROUGHLY.sh (the recorded suites compare wave frames), and say in the response which other actions now keep their sides too. Run probes through python3 tools/job.py run -- ... so a hung Godot stops after 10 min (your last one hung for half an hour).

Changed from the brief: touched `viewport/waves.gd` and added `viewport/confirm_wave_opaque.gdshader` (plus shader warmup in `viewport/main.gd`) per the integrator's `--scope` approval; left `viewport/tools/push_tool.gd` and `viewport/presenter.gd` untouched since the hiding was in the wave shader path.

Tests:
- `tools/TEST_YOUR_CODE_FAST.sh`: passed (parse 10 s, QUICK 569/569 in 37.0 s, all 33 feature suites).
- `tools/TEST_YOUR_CODE_THOROUGHLY.sh`: `holetest`, `infertest`, `movetest`, `zfighttest` matched reference (`same`); `undotest`, `snaptest`, `recttest`, `shelltest`, `rejecttest`, field audit, and all 33 feature suites passed. `facetest` and `mirrortest` differed only from pre-existing A49/H286 component-by-default reference drift (`board 0 assembly: ref= got=a1`).

Follow-up: `tests/reference/facetest` and `tests/reference/mirrortest` (and `viewport/tests/suites/join.gd`) still expect pre-A49 join-by-default behaviour and need refreshing for H286/A49.

Result: the wave laid over the confirmed board (`confirm_wave.gdshader`'s `ALPHA` + `cull_disabled, depth_prepass_alpha` putting confirmed boards in the transparent pass) hid the sides and outline; before `probes/H291-joined-pull-draft/before/join_draft.png`, after `probes/H291-joined-pull-draft/after/join_draft.png`.
