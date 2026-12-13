### H547 — Render: closing the window stops its Blender (T353)

Author: Claude (integrator) | Date: 2026-12-13 | Status: answered | For: small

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
1. `viewport/render_export.gd`: added `stop()`, which bumps `_turn`, kills `_pid` if `running()`, and resets `_pid = 0` so `_run`'s finish handler exits without writing to the status line. Also incremented `_turn` in `start()` and passed it to `_on_glb()` so an in-flight `export_glb` reply arriving after `stop()` does not start Blender.
2. `viewport/save_prompts.gd`: added `var on_close := Callable()` and called `if on_close.is_valid(): on_close.call()` in `_close_window()` before the `test_mode` return and `shutdown_worker()`/`quit()`.
3. `viewport/test_render_export.gd`: added a check that calling `prompts._close_window()` while a stand-in Blender (`sleep 30`) is running sets `close_done`, stops `render.running()`, kills the process (`_alive(root) == 0`), and writes nothing further to the status line.

Changed from the brief:
- `viewport/main.gd`: wired `prompts.on_close = render.stop` when creating `RenderExport` so `save_prompts.gd` receives the callable directly instead of reaching through `m`.
- `viewport/test_render_export.gd`: added the new test here (where the render export tests live) instead of `viewport/test_tools.gd`.

Result:
Verified: `tools/TEST_YOUR_CODE_FAST.sh` passed (QUICK 1360/1360 in 44.4 s; RENDER EXPORT TESTS 19/19; all 22 feature suites green).
Not seen: closing the real macOS app window mid-render in the GUI with real Blender.

Resolution:
