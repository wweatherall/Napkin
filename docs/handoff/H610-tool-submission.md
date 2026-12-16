### H610 — Submit tool operations without manual sync calls (T383)

Author: cedar | Date: 2026-12-16 | Status: queued (after H607, H608, H609, H605, H601) | For: large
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
