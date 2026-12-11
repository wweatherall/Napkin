### H433 — serve.py: the worker's message loop as a table of handlers (architecture review 2026-12-11, item 5)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium

Kind: refactor
Brief effort: files_read=3 questions=0 revisions=0 full=true

Completes: T329 (in part: Part 1 item 5)

References: `docs/proposals/architecture-review-2026-12-11.md` Part 1 item 5 and `architecture-plan.md` ("Beside the
phases"); William, 2026-12-11: *"Yep and yep."* W13 (one worker, many windows, ownership), T70 (seq rules), H282
(`protocol_spec.py` checks every message).

Today: `worker/serve.py` `serve()` is about 430 lines with an `if cmd == ...` ladder for `hello`, `open`, `sync`,
`length`, `inspect_properties`, `bye`, `quit` and the rest; ownership (which window owns a model) and seq checks are
written into the branches, so they can only be tested through a socket.

Reading path: `worker/serve.py` (`serve`, each `cmd` branch, ownership) → `worker/protocol_spec.py` →
`docs/protocol.md` → `worker/test_link_composite.py` (the socket tests).

Touches: worker/serve.py, worker/test_serve_dispatch.py (new)

Request:
1. One handler function per message, in a table keyed by `cmd`; `serve()` keeps the socket loop, reading, the
   message check and the table lookup, and nothing else. Ownership and seq checks become functions the handlers
   call (or a wrapper the table names), each testable without a socket.
2. No message, field or behaviour changes: PROTOCOL_VERSION stays, and every existing test passes unchanged.
3. A new plain test calls the ownership and seq functions directly: a second window opening an owned model, a
   request for a model the window doesn't own, a stale seq.

What can fail:
- Any message's reply changes (`Check: worker/test_link_composite.py` unchanged and passing; the full worker suite).
- An unknown `cmd` still gets today's error reply (`Check: worker/test_serve_dispatch.py`).
- Ownership: a second window on an owned model is refused as today (`Check: worker/test_serve_dispatch.py`).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`
- `worker/test_link_composite.py`, the new test.

Response — claude-juniper-1211-001011 (sonnet-coder), 2026-12-11:
Branch claude/h433-serve-dispatch-table, commit acfede63. `worker/serve.py`: a `Worker` class holds what `serve()`'s
closures held (sessions, owners, clients, to_save, held, the save check) and needs no socket: a connection is
anything with `sendall`. `HANDLERS` maps each request cmd to one function `handler(w, conn, req, t0) -> (resp, after)`
(`on_hello`, `on_open`, `on_sync`, ...); `resp` None means it answered itself (length, hello, flush, bye, quit),
`STOP` that the worker stops. `model_handler` is the wrapper the table names for the `delay_ms` test hook (run
before the handler, as before). `Worker.handle` parses, runs the message check, looks up the handler (`unknown`
when there's none) and sends; `error_reply` is the generic envelope (with `request_id` for inspect_properties).
Ownership is `Worker.claim` / `claim_or_refuse` (the same messages as before); seq is `reply_seq`. `serve()` is only
the socket loop. No message, field or PROTOCOL_VERSION change.
New `worker/test_serve_dispatch.py` (freecadcmd, about 1 s, 27 checks, no socket or worker process): every request in
protocol_spec has a handler; an unknown cmd, a request without cmd and a line that isn't JSON get the generic error;
a second window opening an owned model gets already_open and the owner gets focus, with no session made; sync,
reload, keep_mine, set_units and inspect_properties on another window's model are refused (inspect keeps its
request_id) and nothing moves; a window that takes a free model lets go of its old one; a stale seq after a newer one
and an error's seq come back exactly as sent, and no seq comes back as null; bye and quit. Planted bug (no refusal in
`claim`): 10 checks fail.
Verified: worker/test_link_composite.py 130/0 unchanged; `job.py test` quick passed on acfede63 (scenario
1003 + 1483, properties 105, op contracts 482, dispatch 27, viewport 1114, all 0 failed). `tools/protocol_map.py`
reads the same fields from the new serve.py as the old one did from the old (dumped both and diffed: identical);
`--check` passes.
Changed from the brief: Touches named worker/serve.py and the new test; I also changed tools/protocol_map.py
(it read the `if cmd ==` ladder from serve.py's source and the pre-commit hook refused the commit: it now reads
`HANDLERS`, `model_handler` for delay_ms, and `w.send` / `self.send` / `w.answer`) and docs/protocol.md's code
references (`serve.handle` and friends to the handlers' names), the mechanical consequences (P73).
Changed from the brief: it asked for seq checks as functions; the worker has none to move (T70: it echoes seq and
the window judges freshness, document.gd); I made `reply_seq` the one place a reply's seq is taken, and the test
checks that a stale seq is echoed as sent.
Follow-up: tests/test_coverage.json names the old `serve.*` closures (`serve.handle`, `serve.claim`, ...); the next
coverage run regenerates it with the `Worker.*` and `on_*` names.
For the integrator: none beyond the usual merge; no protocol bump.
Result: acfede63; quick passed, link composite 130/0, serve dispatch 27/0; serve.py's message loop is a table of handlers on a socket-free Worker, with ownership and seq tested directly
