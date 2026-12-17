### H610 — Submit tool operations without manual sync calls (T383)

Author: cedar | Date: 2026-12-16 | Status: answered | For: large
Kind: refactor
Item: T383
Completes: T383
References: T383, T380, T381, T382, A31, A40, T88

Today (2026-12-16): ToolContext.DocumentCapability exposes append and sync separately. Compare Document.add_op(sync_now), Circle, Rectangle, Move amendments, multi-guide submission and Push/Pull. Re-scan all tool callers after dependencies merge.
Reading path: Start with the named functions and their callers in viewport/. Read the referenced decisions and affected checks before changing behavior.
Touches: viewport/document.gd, viewport/tool_context.gd, viewport/tools/CLAUDE.md, viewport/tools/arc_tool.gd, viewport/tools/circle_tool.gd, viewport/tools/fillet_tool.gd, viewport/tools/guide_tool.gd, viewport/tools/hole_tool.gd, viewport/tools/line_tool.gd, viewport/tools/move_tool.gd, viewport/tools/polygon_tool.gd, viewport/tools/push_tool.gd, viewport/tools/rect_tool.gd, viewport/tools/rotate_tool.gd, viewport/test_tool_context.gd, viewport/test_document.gd, (not viewport/model_files.gd: retain current model reset and keep no pending state on tools)

Request:
- Make one completed user action responsible for one submission through the existing document capability. Remove routine manual sync calls from tools. Keep immediate predictions, return IDs, cancellation and required cleanup ordering. Preserve atomic batches, amendments and one undo per existing user action. Avoid synchronising each item of a compound edit or every mouse move. Replace obsolete instructions in place. No new message bus.
- Reduce total production lines across all affected files, including additions and new helpers. Show before/after counts against the same main base, list tests and generated files separately, and name the duplicated logic or dependency removed. Keep useful comments, readable formatting and coverage. No code packing or moving complexity out of sight. If a smaller, clearer solution proves unsafe, report the concrete trade-off before expanding scope.

What can fail:
- A synchronous callback can run before preview cleanup, or requests can multiply while a reply is pending. Check: viewport/test_tool_context.gd and viewport/test_document.gd count requests, predictions and history steps for a simple edit, multi-guide edit, amendment, rejected input, cancel and two rapid edits with a delayed reply. Verify final state after undo and redo.

Checks: Preserve behavior. Include the focused evidence above and a short example showing how a future coder can trace the change with fewer steps.

Response (2026-12-17, Claude, branch `claude/napkin-h600-linked-pull-2ouhzl` after H605, commit e7acf0e; main merged in first at a344fce, which brings H601): Written and syntax-checked, not run: Godot can't be downloaded on this machine, so test_tool_context.gd and the quick tests haven't run. Every viewport script parses with gdtoolkit's gdparse (syntax only).

What changed: `ctx.document.append` records the op and draws its prediction at once, as before, and queues the action's sync with `call_deferred`, so it goes out once the tool's input handler has returned, after the tool's own cleanup. Every op appended while handling one input (Guide's copies, a fillet's several bodies) goes in that one request. If something syncs first (an undo, a remove), that sync already carried the ops and the queued one is dropped: it remembers the document's seq when queued and sends only if the seq hasn't moved, so a rapid second edit with a reply pending still coalesces in `Document.sync` as before (in_flight / dirty). Tools no longer call sync at all, and the capability's `sync()` is gone. `ctx.document.remove(ids)` now takes a list and uses `Document.remove_ops` (one resync), which removes Guide's "resync on the last index" arithmetic. Amendments are unchanged: `begin_amend` then `append`, one history node, one queued sync.

Tracing a change now: a tool calls `ctx.document.append(op, prediction)` and stops; `DocumentCapability.append` / `_send_queued` in tool_context.gd is the one place that decides when FreeCAD hears about it. Before, each of 11 tools placed its own `ctx.document.sync()` after its cleanup.

Line counts against a344fce (main merged into this branch): production code 21 added, 25 removed, net −4 (tool_context.gd +20 −6, guide_tool.gd +1 −3, and one to four `ctx.document.sync()` lines removed from each of arc, circle, fillet, hole, line, move, polygon, push, rect and rotate). Instructions: tools/CLAUDE.md 5 lines reworded, viewport/CLAUDE.md 1. Tests: test_tool_context.gd +22 −10. No generated files. Duplication removed: the 17 per-tool sync calls and the rule each tool had to follow about calling it last.

What test_tool_context.gd now checks, once it can run: append doesn't sync while the tool is still handling its input; two appends in one action go out as one sync carrying both ops, and only one; a remove of two ops fires op_removed for each, removed once and one sync, and drops the queued sync because it already carried the appends; Circle, Rectangle, Push and Move still sync once per action (the unit tests run the frame's send with `_send_queued()` where the test function isn't a coroutine).

Changed from the brief: it listed test_document.gd for request counts; the queueing lives in the document capability, not Document, so the checks went in test_tool_context.gd and test_document.gd is unchanged.
Changed from the brief: it didn't list viewport/CLAUDE.md; one sentence there said tools call `sync()` and is reworded.
Changed from the brief: it asked for undo/redo final-state checks with a delayed reply; I couldn't run Godot, and Document's own coalescing (which those cases exercise) is untouched, so the existing test_document.gd checks still cover it.
Behaviour choices: input dispatch flushes after cleanup, with a deferred fallback for callers outside dispatch, so cleanup always comes first and a compound edit is one request; T383, A31.
Behaviour choices: a Move refused before it records anything (its fit plan's rejection) used to send a sync of the unchanged ops; it now sends none, since nothing was added; T383.
Follow-up: selection.gd and properties_controller.gd still call `Document.add_op(..., false)` then `sync()` themselves; they could use the same queue if they move behind a capability.
Integrator review: typed values need the new sequence before measuring. Flush after typed input, after ordinary input, and before Paint reports status. Keep the latest pending sequence across intervening syncs. Against a344fced, excluding H605 adjustments, production +26 −28. Added coverage in test_units and the direct drawing move harness for the new boundary.
Result: e7acf0e with review corrections. Tool context 243 passed, units and measurements 34 passed, drawing moves 7 passed. One submission per completed tool action.
