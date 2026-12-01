### H265 — T216: sync on a big model about 8x faster

Author: Claude (integrator) | Date: 2026-11-30 | Status: open | For: codex

References: T216; docs/proposals/sync-time-breakdown.md (H262: read sections 1 and its fix); G01. William,
2026-11-30.

The finding: on a 200-board model a sync that changes nothing takes 486 ms, and 465 of it is `Session.export`
recomputing two things for every board every time: `stock_frame` (`plane_fit.snapshot` falls through to
`planar_faces` for boards with a cut or a mirror: 246 ms) and the array row (`Model.arrays_of` scans all ~1,845
objects per board: 184 ms). H262 tried caching the first with the board entry (`_ENTRY_CACHE` under `shape_key`)
and building an array index once per export, inside its probe worker: board lists identical on all 190 syncs,
486 -> 55 ms, a typical op ~500 -> 60-95 ms.

Reading path: H262's report; worker/session.py `export`, `_ENTRY_CACHE`; worker/plane_fit.py `snapshot`,
`planar_faces`; worker/model.py `arrays_of`; the probe's patch: comitatus/04_Personal_Space/opus-coder/
Code_Experiments/h262-sync-probe/ (`tworker.py`, `PROBE_FIX=1`).

Touches: worker/session.py, worker/model.py, worker/plane_fit.py, worker/scenario/99_moved.py.

Request:
- Put the probe's two fixes into the worker properly. The stock frame depends on the solid and its placement: make
  sure the cache key covers everything `snapshot` reads (say what that is), so a move or a resize that keeps the
  shape's hash can't return a stale frame.
- The array index: build it once per export, and say whether `arrays_of`'s other callers want it too.
- While there: the probe found `IdRegistry.accept` + `canon` over all ops take ~8 ms per sync; say whether that is
  worth a follow-up.

Checks: a scenario check "every board's stock frame and row after each step equal a fresh, uncached computation"
(the invariant checker in worker/scenario/context.py is the natural place: it runs after every step); the full
feature suite with the deep lane; the probe's timing before and after on the 200-board model, with the load average.

Result line: the round trip before and after, and what the cache key covers.
