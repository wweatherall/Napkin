### H291 — A joined pull's draft keeps the board's sides and outline until FreeCAD answers

Author: Claude (integrator) | Date: 2026-12-04 | Status: open | For: medium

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
