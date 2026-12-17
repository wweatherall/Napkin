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

---
Response (2026-12-17, opus-coder, Claude session Napkin-H611; branch claude/h611-sync-boundary, commit 7e70bce2)

What changed. `viewport/requests.gd` is new: a small RefCounted object that Document owns (`doc.requests`). It is now the only code that numbers, sends or matches the document's requests. `want_sync()` does what `sync()` used to do to the counters. `send(cmd, fields)` stamps cmd, model and seq: open, reload and keep_mine advance `seq`; a sync carries the latest state's seq and takes the drawing flag; a flush keeps the latest seq. `current(cmd, resp)` says whether a reply answers the latest request of that command still out. `ours(resp)` checks the model. `forget()` is for switching models, and `waited_ms()` times syncs. One table, `awaiting` (cmd -> seq), replaces `in_flight_seq`, `open_seq`, `close_seq`, `outside_seq` and `_outside_command`. `in_flight` is now derived from it: a sync or a reload is out. Document builds each request's fields (`_send`, `send_open`, `send_reload`, `send_keep_mine`, the close flush), takes the answers, and makes every follow-up decision in one function, `_after_answer` (send the waiting state, reload an outside save once a sync has landed, or report idle and flush when closing). It no longer calls `client.send`. Document lists its own reply handlers (`reply_handlers()`); main.gd merges them into WorkerClient's routing instead of naming eight `doc.on_*` handlers itself. worker_client.gd is otherwise unchanged except that `_drain` is folded into `read_replies`, its only caller. The protocol and file formats are unchanged; requests carry the same keys.

Duplicated logic and dependencies removed:
- five per-command sequence variables with their own comparisons, now one `awaiting` table and `current()`;
- five copies of `resp.model == model_path.simplify_path()`, now `requests.ours`;
- three copies of the after-a-reply decision (at the ends of on_sync_reply, on_reload_reply and on_keep_mine_reply), now `_after_answer`;
- main.gd's `sent_clock`, the `sent` signal and the `--true-latency` override of `last_sync_ms`: the recording clock is now `requests.clock`, so request times and the reply hold use one clock;
- main.gd no longer depends on the names of Document's handlers;
- `_send_close_flush`, and `_drain` in worker_client.gd.

Production lines against main 8b6fba7b (whole files):
- document.gd: 1260 -> 1220 (-40)
- main.gd: 946 -> 934 (-12)
- worker_client.gd: 97 -> 92 (-5)
- requests.gd (new): 0 -> 73 (+73)
- properties_controller.gd: 226 -> 226 (0; three `in_flight or dirty` checks became `busy()`)
- save_prompts.gd: 328 -> 328 (0)

Total: 4857 -> 4873 (+16). Code lines only (no blanks, comments or docstrings): 1817 -> 1798 (-19).

Trade-off, as the brief asked: the code went down by 19 lines, but the whole-file total went up by 16. The extra is requests.gd's 5-line header, its 8 docstrings and the two blank lines between functions this code base uses. Folding Requests into Document would bring the total under main's, but Document would issue transport calls again, and the brief rules that out. I kept the separation and the comments.

Tests and generated files, listed apart:
- test_document.gd: +53 -38 (renames, plus one new case)
- test_reconcile.gd: +10 -10 (renames)
- 12 other test files: renames only, about 1 to 3 lines each
- docs/dependency-map.md: regenerated by the commit hook
- docs/protocol.md: the correlation paragraph and two source references
- viewport/CLAUDE.md: a requests.gd entry, and updated document.gd and worker_client.gd entries
- probes/H611-request-traces/: new

Verified:
- Headless tests: DOCUMENT 342/0 (main: 340; the 2 new checks are below), RECONCILE 32/0, TOOL CONTEXT 243/0, UNITS 186/0, SELECTION 68/0, PROPERTIES CONTROLLER 10/0, RENDER EXPORT 19/0, TOOLS 41/0.
- `job.py test` passed on 7e70bce: QUICK 1461/0, INTEGRATE 251/0, every feature test 0 failed.
- The existing cases in test_document.gd and test_reconcile.gd cover reordered, duplicate and stale replies, rapid edits, undo while pending, model switch, late opens, reconnect, outside reload with a newer save and with keep mine, save failure, and close waiting for disk. They pass unchanged apart from the field renames.
- New case in test_document.gd: a model switch while a reload is out. It fails on main (the new model's first sync never goes) and passes here.
- Equivalent request traces: probes/H611-request-traces/trace.gd drives Document through 11 scenarios and 80 steps, the cases above plus drawing while a sync is out. It prints every request sent and the accepted state after each step (seq, in flight, busy, ops, confirmed ids, last answer, revisions, closing, outside). `compare.sh 8b6fba7b` diffs main against the branch. They are identical except in `switch_during_reload`, the bug fixed below.

Tracing a change now, for example "why was my sync reply ignored?": `on_sync_reply` returns at its first line when `requests.current("sync", resp)` is false. `current` compares the reply's seq with `awaiting["sync"]`, and `awaiting` is written in only one place, `Requests.send`. That is two functions in one 73-line file. Before, the same question went through `in_flight`, `in_flight_seq` and `_outside_command`, which were written in seven Document functions, plus main.gd's handler table.

Changed from the brief: Touches named five files; requests.gd is new; the brief offered a small dedicated controller.
Changed from the brief: Touches left out properties_controller.gd and save_prompts.gd; their reads of `doc.in_flight`, `doc.dirty` and `doc.outside_seq` became `doc.busy()`, `doc.resolving()` and (once) `doc.requests.in_flight`; those names moved (P73).
Changed from the brief: Touches left out 12 test files (harness.gd, perf, reject, feedback, linked, move, outside_save, properties, reject quick, status_line, test_tool_context); they read or set fields that moved and now use `busy()`, `requests.in_flight`, `requests.awaiting` or `requests.dirty` (P73).
Changed from the brief: Touches left out docs/protocol.md, viewport/CLAUDE.md and probes/README.md; I updated them to name requests.gd. The commit hook also flagged the reference to the removed `_drain` in protocol.md.
Changed from the brief: the design notes put `test_delay_ms` in Requests; it stays on Document as one of the sync's fields, which Document builds. About 40 test lines set `m.doc.test_delay_ms`, and moving it would have added a reach-through to each of them for no gain.
Changed from the brief: the brief asked for fewer production lines; the total is +16 while code is -19. See the trade-off above.
Behaviour choices: `reset()` (switching models) now also drops a reload or keep_mine still out (`requests.forget`). Before, a reload kept the sync's place, and the next model's edits stayed unsent until a reconnect. Reported by the trace and the new test; G09 (never lose work).
Behaviour choices: under `--true-latency` recording, a stale sync reply is no longer held before it is dropped. Only the current reply is held, because the check now comes first. Recording only, P02.
Behaviour choices: a flush reply with no seq can no longer count as the closing flush's answer when no flush is out. Before, close_seq=-1 matched seq_of's -1. Only the closing flush's own seq counts now; A31.
Follow-up: properties_controller.gd (inspect_properties) and measure_box.gd (length) still match their own replies by request_id and document seq. They could ask `requests` too, so all reply matching sits in one place; that is a second job.
Follow-up: tools/test_integrate.py reaches `job.py hopper_step` -> `unread_william_bundles` without setting NAPKIN_FEEDBACK_DIR. It reads the real ~/Documents/Napkin/Feedback, which macOS refused this session (PermissionError). I ran the gate with NAPKIN_FEEDBACK_DIR pointing at an empty scratch folder; the test should set it itself.
For the integrator: no protocol or file-format change. Merging needs nothing beyond the usual tests. probes/H611-request-traces/compare.sh reruns the trace comparison against any base.
Result: 7e70bce2; DOCUMENT 342/0, RECONCILE 32/0, quick 1461/0, integrate 251/0; requests.gd numbers, sends and matches the document's requests, Document takes the answers (_after_answer); code -19 lines, whole files +16 (requests.gd's documentation); traces identical to main except the fixed switch-during-reload hang

