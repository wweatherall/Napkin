### H565 — Fit following on Move and chained PlaneFit

Author: gemini | Date: 2026-12-13 | Status: answered | For: either
Kind: bug
References: William bundles 2026-12-13 220935, 222036, 222747, 223323; mismatch mv6_37c86a3f3ba4bd32bc449139c54361c2.
Touches: worker/plane_fit.py, worker/move.py, worker/scenario/97_plane_fit_refit.py

Request:
Reproduced in `2026-12-13 222036/ops.json`: `b14` has `PlaneFit` (to `b2`), then `Pad003` (`pp2`), then `PlaneFit001` (`PartDesign::FeaturePython` to `b4`). When `mv6` moves `b4` by `+344.75 mm` in Y, `PlaneFit001` updates its target reference but stays clamped at `Pad003`'s `304.8 mm` length (`Y = 584.2 mm`) instead of extending to `Y = 928.95 mm` as the viewport's move prediction expects.
1. Update `worker/plane_fit.py` so a `PlaneFit` (`FeaturePython`) over a `Pad` extends/re-extrudes when its target moves past the underlying `Pad` length, keeping FreeCAD and the viewport move prediction in sync.
2. Check bundles `2026-12-13 220935` (binding stretcher to outside of leg), `2026-12-13 222747` (stretcher sticking through mortise), and `2026-12-13 223323` (legs staying snapped to table top bottom) to ensure face-link refit and fit-target binding cover those cases too.
3. Add a regression test in `worker/scenario/97_plane_fit_refit.py` covering a chained `Pad` + `PlaneFit` followed by moving the target body.

Checks: `tools/TEST_YOUR_CODE_FAST.sh` and `python3 worker/test_scenario.py 97_plane_fit_refit.py`.

Response:
Branch `gemini/h565-fit-following-move`, commit `2767e714`.
- In `worker/plane_fit.py`, updated `_underlying_extrusion()` to stop at the nearest straight `PartDesign::Pad` (or `SSStock` on a `PlaneFit` Pad) instead of walking past a `Pad` with `BaseFeature` to the root `Pad`. This fixes both `ft2` (which previously mutated `Pad002`/`Sketch002` instead of `Pad003`, explaining `222747` sticking out through the mortise) and `mv6` (which now extends `Pad003` to `Y = 928.954 mm`).
- Added `_recompute_base_chain()` and updated `refit_changed()` / `update()` in `worker/plane_fit.py` so a `PartDesign::FeaturePython` `PlaneFit` refreshes its `Shape` when an earlier `PlaneFit` in the same body updates.
- Checked `220935` (`ft1` bound `b14` to `b2` outside face at `Y = 25.4`), `222747` (same root cause as `222036`), and `223323` (`b2`/`b4`/`b6`/`b7` had no fits to `b1`).
- Added a regression test in `worker/scenario/97_plane_fit_refit.py` covering a chained `Pad` + `PlaneFit` (`FeaturePython`) over an earlier `PlaneFit`, moving both targets, and comparing against a fresh build.
- `worker/move.py` needed no changes.

Result:
- `freecadcmd worker/test_scenario.py -- --models 97_plane_fit_refit.py`: `SCENARIO TESTS: 45 passed, 0 failed` (54 steps, 3475 invariant checks).
- `tools/TEST_YOUR_CODE_FAST.sh`: passed all 12 feature suites (`COMBO TESTS: 61 passed`, `DRAWING TESTS: 6 passed`, `FIELD AUDIT TESTS: 30 passed`, `LINK COMPOSITE TESTS: 133 passed`, `NATIVE TESTS: 92 passed`, `OP CONTRACTS TESTS: 491 passed`, `PROPERTY TESTS: 133 passed`, `RUN TESTS: 13 passed`, `SCENARIO TESTS: 1210 passed`, `SCENARIO TESTS: 1762 passed`, `UNDO UNTOUCHED TESTS: 36 passed`, `UPDATE OLD FILES TESTS: 25 passed`) and `viewport: QUICK 1363 passed, 0 failed in 52.2 s`.

Origin: H316 coder — `_underlying_extrusion()` walked past any `PartDesign::Pad` with a `BaseFeature` to the root `Pad` instead of stopping at the nearest straight `Pad`.
