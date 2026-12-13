### H537 — Six small tooling fixes the coders asked for (H535's digest)

Author: opus-integrator | Date: 2026-12-13 | Status: answered | For: small

Kind: tooling
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: H535's digest of worker feedback (H518, H520, H521, H523, H525, H527, H529); fix in the tool, not the agents.

Touches: viewport/test_tools.gd, viewport/test_render_export.gd, viewport/tests/harness.gd, tools/brief_touches.py,
tools/job.py, tools/render.py, tools/test_inventory.py, tools/test_test_inventory.py, tools/launch.py, tools/LAUNCH_A_WORKER.py,
tools/test_integrate.py, worker/CLAUDE.md

Request (each its own commit):
1. Test helpers in `tests/harness.gd`: the screen distance in px between two model points, and save/restore of the camera;
   one shared `FakeStatus` for the headless tests (`test_render_export.gd` keeps none of its own). Use them in one place each.
2. `brief_touches.py` `PINS`: an export command pins `worker/serve.py` and `worker/export.py` (H520 had to add serve.py).
3. `job.py` `digest_brief`: beside each unread William bundle, name a brief or To-do that already quotes that bundle's id.
4. `tools/render.py`: Blender's progress lines reach the log as they happen (line-buffered or flushed from a
   `render_stats` handler), so the H521 bar moves during a render.
5. A new `worker/test_*.py` no longer fails `test_test_inventory.py` until someone runs `test_inventory.py --missing`:
   the inventory picks it up itself, or the failure says the one command to run. Say which.
6. `LAUNCH_A_WORKER.py --job <id>` (the default when given a job), so H529's double-launch check matches the job, not any
   pending launch for the agent. Checks in tools/test_integrate.py.

Result line: the six, one line each.

Response:
1. Added `FakeStatus`, `_screen_distance`, `_save_camera`, and `_restore_camera` to `viewport/tests/harness.gd`; removed `FakeStatus` from `viewport/test_render_export.gd` (now uses `Harness.FakeStatus`) and exercised `_screen_distance`, `_save_camera`, and `_restore_camera` in `viewport/test_tools.gd` (`fdce65c3`).
2. Added `"export"` to `brief_touches.PINS` (`worker/serve.py` and `worker/export.py`) and `--export` to `brief_touches.py` (`ad403cf5`).
3. Added `_bundle_references()` to `tools/job.py` so `digest_brief` appends `(quoted in ...)` beside each unread William bundle already quoted in `docs/handoff/*.md` or `03_Past_Decisions/{work,questions}/*.md`, while `digest_bundle_names` strips the suffix (`1df61a84`).
4. Added `_flush_output` (flushing Python stdout/stderr and C `fflush(NULL)`) on `bpy.app.handlers.render_stats` plus `reconfigure(line_buffering=True)` in `tools/render.py` (`12c57159`).
5. The inventory picks up new `worker/test_*.py` files itself (`mutate.py` already calls `test_inventory.refresh_missing()`); updated `tools/test_test_inventory.py` to test `refresh_missing` in a temp repo instead of failing on `ROOT`, and noted this in `worker/CLAUDE.md` (`2e46e351`).
6. Added `--job <id>` to `tools/launch.py` (`LAUNCH_A_WORKER.py`) so `pending_hopper_launch` matches only that job when given, with checks in `tools/test_integrate.py` (`0c02f3a2`).

Changed from the brief: none.

Result:
1. Harness helpers (`_screen_distance`, `_save_camera`/`_restore_camera`, shared `FakeStatus`) added in `viewport/tests/harness.gd` and used in `viewport/test_render_export.gd` and `viewport/test_tools.gd` (TOOL TESTS 41/41, RENDER EXPORT TESTS 18/18).
2. `brief_touches.py` `PINS["export"]` / `--export` pins `worker/serve.py` and `worker/export.py` (HANDOFF TESTS 38/38).
3. `job.py` `digest_brief` names quoting briefs/To-dos beside unread William bundles (JOB DIGEST TESTS 5/5, READ WILLIAMS FEEDBACK TESTS 8/8).
4. `tools/render.py` flushes Python and C stdio via `bpy.app.handlers.render_stats` and line-buffered streams.
5. New `worker/test_*.py` files are picked up automatically by `test_inventory.refresh_missing()` (`mutate.py`), so `test_test_inventory.py` tests `refresh_missing` directly (TEST INVENTORY TESTS 17/17).
6. `LAUNCH_A_WORKER.py --job <id>` scopes `pending_hopper_launch` to that job (INTEGRATE TESTS 167/167).
Quick test passed on `0c02f3a2`: parse 36 s, QUICK 1335/1335 in 41.5 s (6 lanes), all 47 feature suites passed.
