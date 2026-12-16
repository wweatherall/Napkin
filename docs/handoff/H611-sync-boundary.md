### H611 — Separate FreeCAD request scheduling from document state (T384)

Author: cedar | Date: 2026-12-16 | Status: queued (after H610, H598) | For: large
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
