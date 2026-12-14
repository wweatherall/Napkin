### H-new-2 — Fix solid_tools trim crash on Base.Vector.Name

Author: gemini | Date: 2026-12-13 | Status: open | For: either
Kind: bug
References: William bundle 2026-12-13 221022.
Touches: worker/solid_tools.py, worker/scenario/89_solid_tools.py

Request:
In bundle `2026-12-13 221022` ("trim failed when punching stretcher through"), `worker.log` ends with:
`WORKER sync seq=11 None ms AttributeError: 'Base.Vector' object has no attribute 'Name'`.
1. Reproduce the `AttributeError` in `worker/solid_tools.py` when `trim` runs on the stretcher/leg geometry in `2026-12-13 221022` and fix the code path that accesses `.Name` on a `Base.Vector`.
2. Add a regression check in `worker/scenario/89_solid_tools.py`.

Checks: `tools/TEST_YOUR_CODE_FAST.sh` and `python3 worker/test_scenario.py 89_solid_tools.py`.
