### H-new-1 — Fit following on Move and chained PlaneFit

Author: gemini | Date: 2026-12-13 | Status: open | For: either
Kind: bug
References: William bundles 2026-12-13 220935, 222036, 222747, 223323; mismatch mv6_37c86a3f3ba4bd32bc449139c54361c2.
Touches: worker/plane_fit.py, worker/move.py, worker/scenario/97_plane_fit_refit.py

Request:
Reproduced in `2026-12-13 222036/ops.json`: `b14` has `PlaneFit` (to `b2`), then `Pad003` (`pp2`), then `PlaneFit001` (`PartDesign::FeaturePython` to `b4`). When `mv6` moves `b4` by `+344.75 mm` in Y, `PlaneFit001` updates its target reference but stays clamped at `Pad003`'s `304.8 mm` length (`Y = 584.2 mm`) instead of extending to `Y = 928.95 mm` as the viewport's move prediction expects.
1. Update `worker/plane_fit.py` so a `PlaneFit` (`FeaturePython`) over a `Pad` extends/re-extrudes when its target moves past the underlying `Pad` length, keeping FreeCAD and the viewport move prediction in sync.
2. Check bundles `2026-12-13 220935` (binding stretcher to outside of leg), `2026-12-13 222747` (stretcher sticking through mortise), and `2026-12-13 223323` (legs staying snapped to table top bottom) to ensure face-link refit and fit-target binding cover those cases too.
3. Add a regression test in `worker/scenario/97_plane_fit_refit.py` covering a chained `Pad` + `PlaneFit` followed by moving the target body.

Checks: `tools/TEST_YOUR_CODE_FAST.sh` and `python3 worker/test_scenario.py 97_plane_fit_refit.py`.
