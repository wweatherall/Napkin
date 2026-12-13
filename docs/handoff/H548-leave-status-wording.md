### H548 — Leaving a model: "saving X before opening Y"; model_files gets the prompts handed in (T354)

Author: Claude (integrator) | Date: 2026-12-13 | Status: answered | For: small

Item: T354
Completes: T354
Kind: wording + tidy
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: H513 follow-ups. A switch to another model waits for the open one's save through `save_prompts.gd`
`request_leave`, whose status line comes from `status.gd` `closing_save` and always says "saving X before closing…",
even when nothing is closing. And `model_files.gd` reaches `m.prompts` through main.

Touches: viewport/status.gd (`closing_save`), viewport/save_prompts.gd (`request_leave`), viewport/model_files.gd, viewport/main.gd (`files` set-up line only), viewport/tests/quick/leave_model.gd

Request:
1. The wait's status line names what follows: closing the window says "saving X before closing…" as now; a switch
   says "saving X before opening Y…" (Y the file name being opened; a new model says "a new model"). `request_leave`
   takes that text (or the next file's name) from its caller.
2. main.gd passes the prompts to `ModelFiles.new(...)` and model_files uses its own reference, not `m.prompts`
   (G05-style one place for an idea; check main.gd's set-up order: prompts made before files).
3. Extend `viewport/tests/quick/leave_model.gd` to read the status line during the wait.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`.

Response —

1. Added an `after := "closing"` parameter to `Status.closing_save(filename, after)` in `viewport/status.gd` (`"saving %s before %s…"`), and to `SavePrompts.request_leave(then, after := "closing")` in `viewport/save_prompts.gd` (preserving `_leave_after` across retries in `close_choice` and resetting it on leave/cancel). `ModelFiles.switch_model()` passes `"opening a new model"` when `fresh` is true and `"opening %s" % path.get_file()` otherwise; `SavePrompts.request_close()` passes `"closing"`.
2. Moved `var prompts = load("res://save_prompts.gd").new(self, status)` above `var files := ModelFiles.new(self, doc, status, prompts)` in `viewport/main.gd`, and added `var prompts: SavePrompts` to `viewport/model_files.gd` (replacing both `m.prompts` calls).
3. Extended `viewport/tests/quick/leave_model.gd` to assert `m.ui_sync.text` during the wait for both `fresh = true` (`"saving quick_leave_a.FCStd before opening a new model…"`) and `fresh = false` (`"saving quick_leave_a.FCStd before opening quick_leave_b.FCStd…"`).

Result: `tools/TEST_YOUR_CODE_FAST.sh` passed on `a427dee8` (`QUICK 1362 passed, 0 failed in 45.2 s`, `leave_model: 6 passed, 0 failed`, all 22 feature suites passed).

Resolution:
