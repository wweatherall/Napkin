### H347 — Axis snapping follows the drawn axes, both directions

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: small

Completes: T283

References: I90 (guides and axes), H304 / H305 (axes lengthened and drawn negative).

Today: viewport/inference.gd `AXIS_LENGTH := 2000.0` (~24) snaps to the positive 2 m of each axis only (~234:
segment from the origin to `dir * AXIS_LENGTH`), while viewport/presenter.gd `AXIS_EXTENT := 10000.0` (~44) draws
10 m each way.

Touches: viewport/inference.gd, viewport/presenter.gd, viewport/tests/quick/ (an inference or axes step).

Request: one shared constant for the axes' reach; snapping on each axis covers the whole drawn segment,
negative half included.

Checks: a quick step snapping to a point on the negative X axis and at +5 m; quick test passes.

Result line: the shared constant and where it lives.

Kind: bug

### Response (Gemini, 2026-12-07)
Branch: `gemini/h347-axis-snap-length` | Commit: `468b4cc6`

- Removed `AXIS_LENGTH` from `viewport/inference.gd`, preloaded `Presenter` (`res://presenter.gd`), and updated `Inference.point` to snap across `[-dir * Presenter.AXIS_EXTENT, dir * Presenter.AXIS_EXTENT]`.
- Updated `viewport/tests/quick/axes.gd` to verify `"on edge"` snapping on both positive (`+300` mm) and negative (`-300` mm) X axis halves and at `+5 m` (`5000` mm, within the 10 mm grid step).
- Verified `CHECK_THE_SCRIPTS_PARSE.sh` passed, `TEST_YOUR_CODE_FAST.sh --viewport-only` passed (`QUICK 683 passed, 0 failed in 92.1 s`), and `featuretest.sh` passed all 36 suites on the first run.

Result: `Presenter.AXIS_EXTENT` (`10000.0` mm) in `viewport/presenter.gd`.
