### H338 — One protocol version; the worker guide's board kinds as a table

Author: Claude (integrator) | Date: 2026-12-07 | Status: open | For: claude

Completes: T266

References: W13 (window and worker share a worker only when they speak the same protocol), G02. William, 2026-12-07:
"do all three".

Today: the protocol version is written twice, `viewport/main.gd:820` (`const PROTOCOL_VERSION := 44`) and
`worker/serve.py:31`, and `worker/test_link_composite.py` pins them equal; tools/brief_touches.py adds all three
to every brief that adds an op. main.gd changed in 23 commits in the week to 2026-12-07, most of them only for this
bump. Separately, worker/CLAUDE.md's model-structure bullets (the "Copies are linked" bullet especially) are a long
paragraph every array job rewrites: changed 22 times that week, and its merge conflict stopped H329.

Reading path: viewport/worker_process.gd `worker_of` / `hello` (~106-114); worker/serve.py hello (~342) and its
`op_contracts`; viewport/message_check.gd (uses hello's spec); worker/test_link_composite.py (~261);
tools/brief_touches.py (~33).

Touches: viewport/main.gd, viewport/worker_process.gd, worker/serve.py, worker/test_link_composite.py,
tools/brief_touches.py, docs/protocol.md, worker/CLAUDE.md, viewport/CLAUDE.md.

Request:
1. The worker's protocol version lives in serve.py only. What the window must still guard against is a worker whose
   ops it can't speak; decide the cleanest check and say it in the response, for example: the window shares a
   worker when the worker's `op_contracts` cover every op type the window sends (from the tool registry and
   document.gd), else starts its own; or the window keeps a single `MIN_PROTOCOL` changed only on a real break. A new
   op then touches serve.py and the op's module, not main.gd. Keep W13's behaviour: a worker that can't serve this
   window is never shared, and the window says why in worker.log.
2. Update the pin test and brief_touches.py to the new rule.
3. Rewrite worker/CLAUDE.md's model-structure section about board kinds as a table, one row per kind: plain Body,
   component (App::Part + Link), LinearPattern row and its stations, Draft Ortho row, Draft Point row, mirror,
   outside stack (A57/A58), legacy (until H336 lands). Columns: FreeCAD objects, SSRole/marks, how a station's
   shape is read, where an inside / outside feature goes, the rulings. Same facts, nothing dropped: check each
   sentence of the old bullets lands in a cell or a note under the table.

Checks: quick and full gate pass; a window started against a worker from main before this change behaves as W13
says (shares it or starts its own, with the reason logged), described in the response.

Result line: the new compatibility rule, and the guide section's length before and after.

Kind: refactor
