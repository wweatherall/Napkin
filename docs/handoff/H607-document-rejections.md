### H607 — Let the document own rejection and removal of dependent actions (T380)

Author: cedar | Date: 2026-12-16 | Status: open | For: large
Kind: refactor
Item: T380
Completes: T380
References: T380, A31, T39, H264, G04

Today (2026-12-16): BoardView.apply_sync removes actions. Rejections.on_wave_finished does too, and on_rejected writes directly into history. Trace these paths through Document.reject, rejected_ids, remove_ops and waves.gd.
Reading path: Start with the named functions and their callers in viewport/. Read the referenced decisions and affected checks before changing behavior.
Touches: viewport/document.gd, viewport/rejections.gd, viewport/board_view.gd, viewport/tests/quick/reject.gd

Request:
- Make the document the sole writer of rejected action state, failure reasons and dependent removal. Keep existing undo, branch and rejection grouping rules. A view may report that an animation finished, but it must not choose which operations to drop. Reuse the document’s existing rejection bookkeeping. Keep render objects and animation callbacks out of the state decisions. Preserve visible feedback and timing where needed. Make rejection work even without a view.
- Reduce total production lines across all affected files, including additions and new helpers. Show before/after counts against the same main base, list tests and generated files separately, and name the duplicated logic or dependency removed. Keep useful comments, readable formatting and coverage. No code packing or moving complexity out of sight. If a smaller, clearer solution proves unsafe, report the concrete trade-off before expanding scope.

What can fail:
- An absent or late wave could leave a rejected edit in history or erase a later independent edit. Check: viewport/tests/quick/reject.gd drive a rejected parent, dependent and unrelated edit with and without animation. Check one removal and resync, correct history reason, undo and a late completion after changing models. Exercise the headless document path too.

Checks: Preserve behavior. Include the focused evidence above and a short example showing how a future coder can trace the change with fewer steps.
