### H611 — Separate FreeCAD request scheduling from document state (T384)

Author: cedar | Date: 2026-12-16 | Status: answered | For: large
Kind: refactor
Item: T384
Completes: T384
References: T384, T383, A31, A36, T39

Today (2026-12-16): Trace Document.sync, _send, on_sync_reply and the send sites for open, flush and outside edits. Follow main.gd worker reply bindings and WorkerClient.dispatch_reply, including reconnect and the distinct saved reply.
Reading path: Start with the named functions and their callers in viewport/. Read the referenced decisions and affected checks before changing behavior.
Touches: viewport/document.gd, viewport/worker_client.gd, viewport/main.gd, viewport/test_document.gd, viewport/test_reconcile.gd

Request:
- Consolidate scheduling, transport and reply routing at one existing connection boundary or a small dedicated controller if that removes more code. Document owns intent, history and accepted state. It should not issue transport calls or know rendering. Keep one authority for matching replies to model and sequence, preserve in-flight coalescing and separate geometry confirmation from durable save. Retain existing protocol and file formats. Avoid a shadow copy of state, per-command forwarding layers or a global event bus. Verify model and view boundaries with the smallest useful existing check.
- Reduce total production lines across all affected files, including additions and new helpers. Show before/after counts against the same main base, list tests and generated files separately, and name the duplicated logic or dependency removed. Keep useful comments, readable formatting and coverage. No code packing or moving complexity out of sight. If a smaller, clearer solution proves unsafe, report the concrete trade-off before expanding scope.

What can fail:
- A stale answer can overwrite newer work or close an unsaved file. Check: viewport/test_document.gd and viewport/test_reconcile.gd cover reordered and duplicate replies, rapid edits, undo while pending, model switch, reconnect, external reload, save failure and close waiting for disk confirmation. Show equivalent request traces and accepted state.

Checks: Preserve behavior. Include the focused evidence above and a short example showing how a future coder can trace the change with fewer steps.

Design notes from PR #3 (implementation still pending)
- A small `Requests` object (or WorkerClient itself, since it already owns transport and routing) takes `seq`, `in_flight`, `in_flight_seq`, `dirty`, `sent_at`, the drawing flag and `test_delay_ms`, and is the only thing that stamps and matches `seq`. Its API: `want_sync()` (today's `sync()` bookkeeping), `send(cmd, fields)` for open, flush, reload and keep_mine, and `current(resp)` answering whether a reply is the one in flight.
- Document keeps the oplog, history, accepted state and save revisions, builds each request's fields, and replaces its five `client.send` calls with calls on that object. It registers its own reply handlers there instead of main.gd listing them.
- `on_sync_reply` splits into "is this the answer that counts" (the requests object) and "take the answer" (Document); the follow-up decisions (send again, reload, flush for close, idle) stay in Document as one function called after a reply is taken.
- Done in that order, each step is checked by the existing tests before the next: test_document.gd for reordered and duplicate replies, rapid edits, undo while pending, model switch and reconnect; test_reconcile.gd for external reload and the order inside apply_sync; the close cases (save failure, close waiting for disk) in test_document.gd.

Response (2026-12-17, Claude, branch `claude/project-thread-upkrd9` from main 8b6fba7b, commit 3e35f9b8): Done, smaller than the design notes above, and tested here in Godot 4.6 (Linux, headless and on a virtual screen) with FreeCAD 1.1.4.

What changed: every request Document sends (sync, open, flush, reload, keep_mine) now leaves through one function, `_request(cmd, fields)`, which stamps `cmd`, `model` and `seq`, so the seq a reply is matched by is set in one place. Document lists the replies it takes in `reply_handlers()`, and main.gd merges that into the client's table instead of naming eight Document handlers itself. What follows a reply (send what changed meanwhile, or emit `idle` and save for a close) is one function, `_send_or_idle()`, used by the sync, reload and keep_mine replies; before, the same five-line branch was written three times, slightly differently. `request_drawing` marks the document dirty in both branches instead of only one. The protocol and file formats are unchanged.

Line counts against main 8b6fba7b: production document.gd +39 −31, main.gd +1 −8: +40 −39, net −1. Tests: none changed. No generated files. Duplication removed: the after-reply branch (three copies), five hand-built request dictionaries, and main.gd's list of Document's replies.

Evidence: the request trace of test_document.gd and test_reconcile.gd (every request the fake client was sent, with random tokens masked) is identical before and after: 165 requests (114 sync, 22 reload, 13 open, 11 keep_mine, 3 flush, 2 length). test_document.gd 340 passed, 0 failed; test_reconcile.gd 30 passed, 2 failed, the same 2 on main (both call `/usr/bin/lockf`, which only a Mac has); test_tool_context.gd 243/0; test_units.gd 186/0; every script parses. The full quick test fails the same sections on main and on this branch here: save_failure, leave_model and two worker-link save checks (this machine runs as root, so a read-only file still saves) and one picking check.

Tracing a change now: to see what Document asks FreeCAD, search `_request(` in document.gd (five calls); to see what it does with an answer, read `reply_handlers()`, then `_send_or_idle()` for what comes next. Before, the requests were five `client.send({...})` dictionaries, the reply list was in main.gd, and the follow-up was three separate branches.

Changed from the brief: it asked that Document not issue transport calls and that scheduling (seq, in_flight, dirty, sent_at) move to a Requests object or WorkerClient. I didn't do that part. 19 files read `in_flight`, `dirty`, `seq` or the `*_seq` fields straight off Document (main.gd, properties_controller.gd, save_prompts.gd, measure_box.gd, viewport/CLAUDE.md and the tests), so moving them means either forwarding properties on Document, which the brief rules out, or changing all those readers, which adds lines instead of removing them. What's here is the safe part: one way out, one list in, one follow-up step.
Changed from the brief: worker_client.gd, test_document.gd and test_reconcile.gd are unchanged; the trace comparison above is the evidence instead of new checks.
Changed from the brief: one file outside Touches, viewport/tests/quick/properties.gd, in a separate commit (8817d583): the Board history check that a refused step's button turns red looked for the red pulse after four frames and a screenshot; on a loaded machine the pulse had already ended. It failed on main here too (1 of 6 runs), and on this branch until fixed (passes 3 of 3 after).
Follow-up: if the Requests object is still wanted, it is a separate job that changes the readers of `in_flight`, `dirty` and the `*_seq` fields at the same time.
