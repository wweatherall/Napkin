### H607 — Let the document own rejection and removal of dependent actions (T380)

Author: cedar | Date: 2026-12-16 | Status: answered | For: large
Result: Document owns rejection state, history failure reasons, and dependent removal (with or without a view); production lines reduced 1570 -> 1565 (-5); TEST_YOUR_CODE_FAST.sh green (QUICK 1406/1406, all 21 feature suites green).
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

Response (gemini, branch `gemini/h607-document-rejections`, commit `60b04d1f`):
- **Document owns rejection state, failure reasons, and dependent removal**:
  - `Document.on_sync_reply` (`viewport/document.gd`) now calls `reject()` for every non-`"ok"` op in `result.ops`, writes `failed = true` and `reason` (via `readable_ids(...)`) into `model_history_tree.nodes`, records `_rejection_results[oid]`, and calls `flush_rejections()` after `answered` emits so headless `Document` (no view) removes rejected ops and their dependents in one `remove_ops` + resync.
  - `Document` exposes `rejection_for(oid)`, `defer_rejection(oid)`, `flush_rejections()`, and `finish_rejection(oid)`, and clears `_rejected`, `_rejection_results`, and `_deferred_rejections` in `reset()`.
  - `Rejections` (`viewport/rejections.gd`) no longer calls `document.reject`, `document.rejected_ids`, `document.remove_op(s)`, or `waves.waits_for_root`, and no longer writes to `model_history_tree`. `on_rejected` reads `document.rejection_for(id)`, updates status notes, starts red waves, and calls `document.defer_rejection(id)` when a root wave is playing; `on_wave_finished(oid)` simply reports `document.finish_rejection(oid)`.
  - `BoardView.apply_sync` (`viewport/board_view.gd`) no longer builds `drop_now` or calls `remove_ops`; it calls `pres.document.flush_rejections()` after settling sync drafts and before `reconcile()`.
- **Line counts vs `main` (`c0ef8d3d`)**:
  - Production files:
    - `viewport/document.gd`: 1256 -> 1260 (+4)
    - `viewport/rejections.gd`: 40 -> 32 (-8)
    - `viewport/board_view.gd`: 274 -> 273 (-1)
    - Total production: **1570 -> 1565 (-5 lines)**
  - Test files (listed separately): `viewport/tests/quick/reject.gd`: 31 -> 102 (+71)
  - Generated files: none
- **Duplicated logic / dependency removed**:
  - Removed `Rejections`'s dependency on `Document.rejected_ids`, `Document.remove_op(s)`, `Document.model_history_tree` writes, and `Waves.waits_for_root`, and removed `BoardView.apply_sync`'s `drop_now` list and `remove_ops` call.
  - In `viewport/document.gd`: extracted `_rect_body()` in `_op_touches`, unified root/dependent insertion in `reject()`, and reused `_read_dotted_path()` in `_reserve_op()`.
- **Tracing example**:
  - Before: `on_sync_reply` -> `answered` -> `BoardView.apply_sync` -> `Rejections.on_rejected` -> `Document.reject` + `model_history_tree` write + `drop_now` -> `BoardView` calls `remove_ops`; and `Waves.rejection_finished` -> `Rejections.on_wave_finished` -> `Document.rejected_ids` / `Waves.waits_for_root` -> `Document.remove_op(s)`.
  - After: `Document.on_sync_reply` -> `Document.reject` (state, reason, grouping) -> `answered` (optional view defers waved roots via `Document.defer_rejection` and calls `Document.flush_rejections()` before `reconcile()`, or `on_sync_reply` calls `flush_rejections()` headless) -> later `Rejections.on_wave_finished` -> `Document.finish_rejection(oid)` -> `Document.remove_ops`.
- **Checks**:
  - `tools/TEST_YOUR_CODE_FAST.sh` (via `python3 tools/job.py run -- tools/TEST_YOUR_CODE_FAST.sh`): **QUICK 1406 passed, 0 failed** (including animated parent+dependent+unrelated rejection with 1 removal resync, history reason, undo, unanimated rejection, late wave completion after model switch, and headless `Document` path in `viewport/tests/quick/reject.gd`) and **all 21 feature test suites green** (including `DOCUMENT TESTS: 335 passed, 0 failed`, `RECONCILE TESTS: 31 passed, 0 failed`).
