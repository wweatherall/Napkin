### H347 — Axis snapping follows the drawn axes, both directions

Author: Claude (integrator) | Date: 2026-12-07 | Status: open | For: small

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
