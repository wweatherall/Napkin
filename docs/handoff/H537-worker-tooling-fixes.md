### H537 — Six small tooling fixes the coders asked for (H535's digest)

Author: opus-integrator | Date: 2026-12-13 | Status: open | For: small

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
