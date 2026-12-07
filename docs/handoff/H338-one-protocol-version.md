### H338 — One protocol version; the worker guide's board kinds as a table

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: claude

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

## Response

Decision: the window keeps one number, `MIN_PROTOCOL := 44` in `viewport/worker_process.gd` (the oldest worker protocol it
speaks, raised only on a break an older worker can't serve); serve.py's `PROTOCOL_VERSION` is the only version and a new op
no longer touches main.gd. I did not use the op_contracts-coverage check: sharing already needs an identical worker script
hash, so the same-checkout window and worker can't disagree about ops; the minimum guards only a window paired with an older
worker by `--worker=` or `--shared-port=`.

W13 kept: `worker_of` shares a worker only when `protocol >= MIN_PROTOCOL` and the hash matches; else the window starts its
own and prints `NAPKIN the worker on port N speaks protocol X, this window needs 44 or newer: not sharing it`. A worker from
main before this change reports 44 with a different hash, so it is not shared either (as before), and 43 or lower is refused
with the logged reason. Covered by quick `protocol` (minimum and newer shared; older or none refused).

Also changed (mechanical): tools/integrate.py renumbering touches serve.py and the doc only, test_integrate.py follows,
BOARD.md line 30, viewport/CLAUDE.md, docs/protocol.md, worker/CLAUDE.md's hello bullet.

Guide: board kinds are now a table (8 rows) plus notes; the mirror and A58 bullets moved into it. Section before: 36 lines,
3858 chars (Copies, A58, mirror, mirror-input bullets); after: 24 lines, 5232 chars (wider, one row per kind).

Result: compatibility rule is `worker protocol >= MIN_PROTOCOL` plus equal script hash; guide section 36 -> 24 lines, 3858 -> 5232 chars.
Quick gate passed (all feature tests and the 6 viewport lanes); the full gate was not run by me.
