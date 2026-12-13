### H524 — Two bugs from William's first printed project: a board won't cut a mirror; a board won't place

Author: opus-integrator | Date: 2026-12-12 | Status: answered | For: medium

Kind: bug
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: T357 (6); William's bundles `2026-12-12 141606` ("a board wont cut a mirror; can you find out why?") and
`141633` ("I can't even place a board for some reason"), and `141518` ("certain things that should be easy were
hard"), in ~/Documents/Napkin/Feedback/ (ops.json, worker.log, godot.log, replay); probes/H510-fit-vanish/replay.py
(replaying a bundle's ops); G10.

Touches: viewport/test_tools.gd, worker/solid_tools.py, worker/push.py, worker/mirror.py, viewport/tools/push_tool.gd, viewport/tools/rect_tool.gd,
worker/scenario, viewport/tests/quick/

Request:
1. Replay each bundle and find the cause. Fix it; if the action can't be done, it is refused saying why (G10),
   never silently.
2. A scenario or quick step for each, failing before.
3. If 141518's "things that should be easy were hard" shows something else concrete in its replay, list it in the
   response.

Result line: each cause and fix.

Response — claude-maple-1212-204849, 2026-12-12:
Replayed 141606/141633 (same ops; the worker took all 12 fine). The window's rejections list (state/session_notes) holds
"an outside push needs a row member or linked instance" for four new_board ops (141633) and the cut: the push tool sent
`outside: true` for any board with a family inside a group, and a mirror's boards (Part::Mirroring in a mirror group) have
no row or instance, so the worker refused. Reproduced in the worker: outside=true fails on b7, the same push without it
(cut, or new_board with support) is ok. Changed from the brief: the fix is in viewport/selection.gd (outside_push_scope
now false in a mirror group) and its test is viewport/test_selection.gd (failed before, passes after), neither in Touches.
141518: no rejections and nothing else concrete in its replay (same ops, minus the failed ones).
Not done: the push wasn't tried by hand in the real app; groups within a mirror (face-pull components) keep their old rule.

Result: cause = the push tool marked mirror boards "outside"; fix = outside_push_scope is false for a mirror group's boards, so cuts and new boards on a mirror work as on any board.
