### H547 — Render: closing the window stops its Blender (T353)

Author: Claude (integrator) | Date: 2026-12-13 | Status: open | For: small

Item: T353
Completes: T353
Kind: bug
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: H509 follow-ups. T353's first half (the first render's "takes a few minutes" note) is already on main
(H521: `render_export.gd` `FIRST_NOTE`, `seen_file`); only the second half is left. `render_export.gd` starts Blender
with `OS.create_process` and keeps `_pid`; `save_prompts.gd` `_close_window()` quits without stopping it, so a window
closed mid-render leaves a Blender running in the background, using the GPU, with no window to say so.

Touches: viewport/render_export.gd, viewport/save_prompts.gd (`_close_window`), viewport/test_tools.gd

Request:
1. `render_export.gd`: a `stop()` that kills a running Blender (as `_run` already does when a new render replaces
   one) and forgets the pid, so its finish handler doesn't write to a closed window's status line.
2. `save_prompts.gd` `_close_window()` calls it before quitting (in test mode too, so a test can check it).
3. A check (where the render tests live today) that a close with a render running stops that process.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`.

Response —

Resolution:
