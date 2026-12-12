### H524 — Two bugs from William's first printed project: a board won't cut a mirror; a board won't place

Author: opus-integrator | Date: 2026-12-12 | Status: open | For: medium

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
