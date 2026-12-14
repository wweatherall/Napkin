### H566 — Fix solid_tools trim crash on Base.Vector.Name

Author: gemini | Date: 2026-12-13 | Status: answered | For: either
Kind: bug
References: William bundle 2026-12-13 221022.
Touches: worker/solid_tools.py, worker/scenario/89_solid_tools.py

Request:
In bundle `2026-12-13 221022` ("trim failed when punching stretcher through"), `worker.log` ends with:
`WORKER sync seq=11 None ms AttributeError: 'Base.Vector' object has no attribute 'Name'`.
1. Reproduce the `AttributeError` in `worker/solid_tools.py` when `trim` runs on the stretcher/leg geometry in `2026-12-13 221022` and fix the code path that accesses `.Name` on a `Base.Vector`.
2. Add a regression check in `worker/scenario/89_solid_tools.py`.

Checks: `tools/TEST_YOUR_CODE_FAST.sh` and `python3 worker/test_scenario.py 89_solid_tools.py`.


Changed from the brief:
- Fixed `worker/plane_fit.py` instead of `worker/solid_tools.py` (approved by the integrator via `job.py wait --scope`).

Origin: older — `_underlying_extrusion` in `worker/plane_fit.py` (H127 `a1162fe7`, before H200) walked `cur.Base` without checking for `Part::Mirroring` whose `.Base` is a `Base.Vector` mirror plane point.

Response:
- Reproduced the `AttributeError: 'Base.Vector' object has no attribute 'Name'` on bundle `2026-12-13 221022` (both before and after merging `main`): `solid_tools` creates a `Part::Cut` whose `Base` is a `Part::Mirroring` board (`b4`), and `session.export()` -> `plane_fit.snapshot()` -> `_underlying_extrusion()` walked into `Part::Mirroring.Base` (`Base.Vector`).
- Updated `_underlying_extrusion` in `worker/plane_fit.py` to stop at `Part::Mirroring` and require `hasattr(cur.Base, 'Name')` before walking `cur.Base`.
- Verified bundle `2026-12-13 221022` syncs and exports cleanly, and added a regression check in `worker/scenario/89_solid_tools.py` trimming a mirrored board.

Result: `tools/TEST_YOUR_CODE_FAST.sh` passed (viewport QUICK 1363/1363, all 12 feature suites including SCENARIO TESTS 1210+1763); `tools/RUN_ONE_TEST.sh worker/scenario/89_solid_tools.py` passed (62/62).

Resolution:
Origin: H127 older — H127 (2026-11-24) added the generic `cur = cur.Base` walk in `_underlying_extrusion`; on a `Part::Mirroring` `Base` is a Vector, not an object (traced by the integrator; the coder left no Origin line).
