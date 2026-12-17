### H-new-1 — Properties and the measure box ask through requests.gd

Author: claude (Napkin thread "One place for FreeCAD replies") | Date: 2026-12-17 | Status: answered | For: integrator
Kind: refactor
References: [[follow-ups#^H611-8f3fa17d76]], T384, H611, H610
Touches: viewport/requests.gd, viewport/measure_box.gd, viewport/properties_controller.gd, viewport/document.gd, viewport/main.gd, viewport/status.gd, viewport/test_properties_controller.gd, viewport/test_tool_context.gd, viewport/test_units.gd, viewport/test_length_asks.gd, viewport/test_properties_asks.gd, viewport/test_reconnect_asks.gd, viewport/test_relink_asks.gd, viewport/CLAUDE.md, docs/protocol.md

Request:
- Follow-up ^H611: properties_controller.gd (inspect_properties) and measure_box.gd (length) still match their own replies by request_id and document seq. Move them onto the request object H611 added, so all reply matching sits in one place (one authority, A31/T384). Protocol and file formats unchanged.
- William's process for this job: build it, have a challenger try to break it with failing tests, fix what breaks, then open one PR for the integrator.

What can fail:
- A stale answer types a wrong value or shows the wrong body's properties. Checks: test_length_asks.gd, test_properties_asks.gd.
- A lost or out-of-date answer leaves the tool or panel waiting forever. Checks: test_length_asks.gd (hover not frozen), test_reconnect_asks.gd, test_relink_asks.gd.

---
Response (2026-12-17, claude; branch claude/napkin-reply-routing-g2ial5)

What changed. requests.gd gains "asks": `ask(cmd, fields)` numbers the request per command and remembers the latest one (request_id, seq, model); `answer(cmd, resp)` says whether a reply is the latest ask's answer and still about the model as it is now (same seq and model; for inspect_properties also nothing in flight or dirty, as before); `waiting(cmd)` and `drop(cmd)`. `forget()` and the new `Document.on_link_down()` end asks. properties_controller.gd loses `_send` and its own request_id counter and model check; measure_box.gd loses its own length counter, seq and model checks. The messages sent are the same as main's (inspect_properties carries model and seq; length carries neither, as protocol_spec requires).

Behaviour choices (found by the challenger, all small):
- A length answer that no longer counts now clears the measure box's waiting state, so the tool's hover isn't left frozen (main froze it after an undo/edit/model switch mid-ask).
- A lost link ends asks at link_down, not link_up, so an ask typed while the link is down goes out on the new link and is answered.
- The status line leaves "Evaluating length…" when that answer is dropped (`Status.length_dropped`).
- A hidden Properties panel still consumes its answer, so a later answer isn't mistaken for it.

H610 (selection.gd and properties_controller.gd calling add_op then sync): left out. It's about sending ops through the queued sync, not about matching replies; Properties sends one edit at a time, so there's nothing to coalesce; and the T345 linked-values thread is changing Properties edits now.

Challenger rounds (subagents writing failing tests):
1. Stale and reordered answers, undo/edit/outside reload/model switch mid-ask, rapid inspects. Broke: stale length answer froze the tool's hover. Fixed, tests kept in test_length_asks.gd and test_properties_asks.gd.
2. Reconnect, hidden panel, lost worker. Broke: reconnect didn't end asks; hidden panel didn't consume its answer; tool frozen after lost worker. Fixed; test_reconnect_asks.gd.
3. The round-2 fix itself. Broke: ending asks at link_up killed a length typed while the link was down; status stuck on "Evaluating length…". Fixed; test_relink_asks.gd.
4. Interleaved length and inspect asks with the same ids, float/string ids, double request, drop then late answer, model switch then reused ids, ask with no client. No new break.

Production lines against main 7c73d96: +96 −29 (requests +49 −1, measure_box +25 −13, properties_controller +8 −14, document +6, status +6, main +2 −1). It grew: the asks themselves add about 40 lines to requests.gd, and the challenger fixes (link-down, frozen hover, status) add most of the rest. Tests: four new files (658 lines) and small edits to three existing ones.

Follow-up: a length typed while reconnecting is dropped when the reconnect moves seq (same as main).
Follow-up: Properties shows "Reading properties…" while an outside-save choice is held after a link drop, until the choice is made (same as main).
Follow-up: measure_box.set_units still matches its reply by its own units_seq, and mismatch_log's length checks by their own negative ids; both could become asks.

For the integrator: viewport-only. properties_controller.gd and main.gd may also be touched by the T345 linked-values branch (Properties edits); the change here is in the constructor, request() and on_reply, not in _edit.

Original Linux results: Godot 4.6 headless unit tests pass (requests asks 22+14+10+7 new checks; UNITS 186, PROPERTIES CONTROLLER 10, DOCUMENT 342, TOOL CONTEXT 243, SELECTION 68). test_reconcile 30/2 on both this branch and main (mismatch-log file writes, environmental). Quick sections on Linux/xvfb match main: properties, units, status_line, move, linked all pass; reject, picking, leave_model and save_failure fail the same way on main here (running as root, read-only files stay writable; high load). Not run: the macOS app, the full night run.
Result: 7eca0038; macOS reconciliation 32/32 and viewport 1525/1525 in the integrated checkout. Requests now owns reply matching for lengths and Properties.
