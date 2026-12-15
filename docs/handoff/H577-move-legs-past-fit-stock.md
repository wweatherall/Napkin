### H577 — Allow moving mirrored legs when a fitted apron must extend past its trimmed stock

Author: gemini | Date: 2026-12-14 | Status: answered | For: either
Kind: bug
References: William bundle `2026-12-14 075800`, P107.
Touches: worker/plane_fit.py, worker/test_properties.py, worker/test_scenario.py, worker/scenario/98_fit_target_refresh.py

Today:
In William's bundle `2026-12-14 075800` ("I can't move the legs", `/Users/Will/Documents/Napkin/Untitled 4.FCStd`), leg `b2` is mirrored in Y (`m3`) to `b4`, and `[b4, b2]` are mirrored in X (`m5`) to `[b6, b7]`. Apron `b14` (`Board002`) has `ft1` (`PlaneFit`, `SSReverse=False`, target `b2`), then `Pad003` (`Y` from `317.5` to `622.3`), then `ft2` (`PlaneFit001`, `PartDesign::FeaturePython`, `SSReverse=True`, target `b4` at `Y=584.2`).
Because `ft2` was created as a trim fit (`SSReverse=True`) from `Pad003`'s `+Y` end (`Y=622.3`) back to `b4` (`Y=584.2`), moving `b2` in `-Y` (`mv9`, `[0, -188.394515991, -50.799987793]`) or `b7` in `-Y` (`mv10`, `[0, -609.599975586, 0]`) mirrors `b4` outward in `+Y` to `Y=772.59` / `Y=1193.8` — past `Pad003`'s `Y=622.3` end. `plane_fit.geometry()` then computes a negative depth (`(772.59 - 622.3) / -1.0 = -150.3`) and raises `ValueError('The entire target plane must be ahead of the starting end')`, blocking the leg move.

Reading path:
1. `worker/plane_fit.py`: `geometry` (line 607), `refit_changed` (line 779), `update` (line 1000).
2. `worker/scenario/98_fit_target_refresh.py` and `worker/test_properties.py` for existing refit/save/reopen coverage.

Request:
1. Reproduce bundle `2026-12-14 075800` (`Untitled 4.FCStd` + `ops.json` + `mv9` / `mv10`).
2. Fix `worker/plane_fit.py` so a `PlaneFit` (`ft2`) on a board whose target plane moves outward past the trimmed `SSStock` end extends/refits cleanly to the new target plane instead of failing with `"The entire target plane must be ahead of the starting end"`, while still rejecting genuine inversions where the target plane crosses the opposite fixed end of the board (`Y=317.5` / `b2`).
3. Add a regression test (with save/reopen) covering a mirrored-legs + double-fitted-apron move where the target moves past the trimmed stock's original end.

What can fail:
- Save/reopen on a model whose `PlaneFit` switched between trimming and extending; verify `Session` reopen produces the same geometry.
- Genuine inverted fit targets must still raise `ValueError('The entire target plane must be ahead of the starting end')`.

Checks: `tools/TEST_YOUR_CODE_FAST.sh` and `tools/RUN_ONE_TEST.sh worker/test_properties.py` and `tools/RUN_ONE_TEST.sh worker/test_scenario.py --models 98_fit_target_refresh.py`.

Response:
- Reproduced bundle `2026-12-14 075800` (`Untitled 4.FCStd` + `ops.json` + `mv9` / `mv10`), confirming `ft2` (`PlaneFit001`, `SSReverse=True`, `SSStock=Pad003` with `BaseFeature=PlaneFit`) raised `ValueError: The entire target plane must be ahead of the starting end` when `b4` mirrored past `Pad003`'s `Y=622.3` end.
- Updated `update()` in `worker/plane_fit.py` so when a non-rectangular `PlaneFit` with `SSReverse=True` sits on a chained `PartDesign::Pad` (`ext.BaseFeature is not None`), it flips `SSReverse` to `False` (and updates `SSTargetSign` to match `src[2][SSAxis]`) before calling `geometry()`, refitting `Pad003` from its anchored sketch end so both trimming and extending past the free end stay attached while genuine inversions crossing the sketch end still raise `ValueError('The entire target plane must be ahead of the starting end')`.
- Added regression tests in `worker/test_properties.py` covering mirrored legs + double-fitted apron, moving both `leg2` and mirrored `leg7` past the trimmed `Pad` end, `Session` save/reopen preserving the extended geometry, and genuine inversion still failing.
Origin: H316 coder — `update()` shifted `ext.Profile[0]` when `SSReverse=True` on a non-rectangular `PartDesign::Pad` without checking `ext.BaseFeature is not None`, anchoring a chained Pad at its free end instead of its sketch.
Result: `tools/TEST_YOUR_CODE_FAST.sh` passed (viewport QUICK 1392/1392, all 13 feature suites including PROPERTY TESTS 144/144 and SCENARIO TESTS 1210/1210 + 1763/1763); `tools/RUN_ONE_TEST.sh worker/test_properties.py` passed (144/144); `tools/RUN_ONE_TEST.sh worker/test_scenario.py --models 98_fit_target_refresh.py` passed (19/19).
