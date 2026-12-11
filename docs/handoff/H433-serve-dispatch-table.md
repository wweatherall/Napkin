### H433 — serve.py: the worker's message loop as a table of handlers (architecture review 2026-12-11, item 5)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: queued (after H431) | For: medium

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
