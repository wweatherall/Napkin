### H265 — T216: sync on a big model about 8x faster

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: codex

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

Response — Claude (opus-coder), 2026-11-30

- Stock frame: `plane_fit.cached_snapshot(board, cache)` returns `snapshot(board)` from the session's
  `frame_cache` unless `plane_fit.snapshot_key(board)` changed. **The key covers** `shape_key` of the board (its
  solid's handle and placement; a mirror's own shape) and of the Part or Link a mirror unwraps to (whose extrusion
  and placement `source_frame` reads), the board's `Label`, the tip's name, and the fit fields on the tip:
  `SSStock` present, `SSReverse`, `SSAxis`, `SSFitResult`, `SSTargetId`, `SSFitPaused`, `SSFitCorners`. Everything
  else `snapshot` reads (extrusion, plane, sketch, cuts, `Dir`, lengths, placements) feeds the tip's solid, so a
  change recomputes it and gives it a new handle; a move changes the placement in the key. A handle is an address,
  so the cache keeps the keyed shapes alive beside the answer: a freed solid's address can't come back as another
  solid's while its key is stored. The cache is per session and is dropped when the document is replaced or closed.
- Row: `Model.row_sources()` (one pass over the document per export) and `Model.row_of(obj, sources)`, which is
  `arrays_of(obj)[0].SSSource` without the scan (every holder `arrays_of` returns has that SSSource).
  `Session.frames_and_rows()` gives both for every board; `export` and the check use it.
- `arrays_of`'s other callers (move.py x3, assembly.py, object_properties.py) don't need the index now: they run once
  per op or per inspect, ~0.9 ms each on 1,845 objects. A move of a very large selection pays it per moved board
  (200 boards ≈ 180 ms); if that shows up, `row_sources` is the shape of the fix.
- `ids+canon` (~8 ms per sync on 600 ops): worth a follow-up, not urgent. It's ~15% of the 57 ms that's left and
  grows with the op list, not the boards (6,000 ops would be ~80 ms). Remembering the canon of the applied prefix
  would remove most of it.
- Checks: `scenario/context.py`'s invariants now check, after every sync of every scenario model, that each board's
  cached stock frame and row equal `snapshot` and `arrays_of` computed fresh (a name-only key fails it 461 times).
  The scenario's fits all recompute the solid, so dropping the fit fields or the mirror source from the key passed
  it; `99_fit_composite.py` now exports at 45° before the pause and adds "H265 stock_frame follows a fit field and a
  rename that keep the solid" (flips `SSFitPaused` and the Label without a recompute), which fails without the fit
  fields. Dropping the mirror source's `shape_key` isn't caught by any test: a mirror recomputes when its source
  does, so it's there as a guard only.
- Timing, the H262 probe with the inner timers off, main (7c9b6b7) against this branch, alternating, 2 x 8 runs,
  medians of 16: no change 480 -> **57 ms**; push 520 -> 94; push on a cut run 575 -> 148; move 495 -> 73; copy
  507 -> 77; array 521 -> 70; rect 488 -> 69; hole 521 -> 98; paint 496 -> 75; hide 507 -> 92 (undos 60-102 ms).
  Board lists (less mesh names) identical on all 380 syncs; no op failed. Load average high: 13-25 on the main
  runs, ~12 on the branch runs (other apps busy), so the before runs had more contention; but they match H262's,
  taken at 4.8-6.7, within 2%, so the load didn't inflate them much. The model is rebuilt from H254's recipe
  (fixture x 40, 600 ops, 1,842 objects; H262's had one more push), since H261's file was gone. Scripts, results
  and the model: comitatus/04_Personal_Space/opus-coder/Code_Experiments/h265-export-probe/.

Changed from the brief: Touches named 99_moved.py; I didn't need it. I changed `worker/scenario/context.py` (the
brief names it for the check) and `worker/scenario/99_fit_composite.py` (two exports and one check, so the key's
non-geometry fields are tested). For: was codex; Claude took it from the board.

Result: no-change sync on 200 boards 480 -> 57 ms (a typical op ~500 -> 60-100 ms), board lists identical on 380
syncs; the frame cache key covers the board's and a mirror's source's shape handle and placement, the Label, the tip
name and the tip's fit fields, with the shapes held alive; quick test 525/0 with every feature test passing, deep
scenario 1194/0.
