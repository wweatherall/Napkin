# Where a sync's time goes on a big model (T213, H262)

H257 measured a sync round trip of ~480 ms on a 200-board model, against ~8 ms on the 5-board fixture. The
snapshot probe (H254, section 3) put one op's `Session.sync` at 22 ms on the same model. William asked (2026-11-30)
where the rest goes, so the next jobs can be focused.

**Answer: almost all of it is `Session.export` rebuilding two things for every board on every sync, even when
nothing changed.** On 200 boards a sync that changes nothing takes 486 ms. 465 ms of that is `export`:

1. **`stock_frame` (`plane_fit.snapshot`): 246 ms, 51% of the round trip.** For the 120 boards that have a cut or
   are mirrors, `snapshot` falls through to `planar_faces`, which walks the solid's faces in FreeCAD (`Shape.Faces`,
   `Face.Surface`, `ParameterRange`, `normalAt`, `valueAt`) and dedupes them in Python. That's 2 to 3 ms per board.
   It's the only per-board geometry in `export` that isn't cached: the rest of the entry sits in `_ENTRY_CACHE`
   under `shape_key`.
2. **`row` (`Model.arrays_of`): 184 ms, 38%.** Every board scans all 1,845 document objects for array holders, a
   Python `getattr` per object: 200 × 1,845 = 369,000 property lookups (0.9 ms per scan).

FreeCAD's own work (the op's handler, recompute, undo) is 2 to 64 ms. That's the 22 ms the snapshot probe saw,
because it timed `Session.sync` alone and not the export, the JSON or the socket.

**The fix to try first: cache `stock_frame` with the board entry, and build the array index once per export.**
Tried here as a patch inside the probe worker (no app code changed), on all ten op types, 16 syncs each. The board
lists matched the unpatched worker's on all 190 syncs. The no-change round trip went from **486 to 55 ms**, and a
typical op from ~500 to 60–95 ms. G01's confirmation wave on a 200-board model would come back about 8x sooner.

## How it was measured

FreeCAD 1.1.4 `freecadcmd` with clean `-u`/`-s` configs, on an Apple M1 with 16 GB. The 1-minute load average
was **4.8 to 6.7** throughout: higher than H254's 2.8 to 4.2, because other sessions were open, though the hopper
ran only this job. The model is H261's `source.FCStd`: H254's 200-board model (the scenario fixture forty times,
600 ops) plus one push, 601 ops, 1,845 FreeCAD objects. It has no board rows (its pin rows are Draft arrays of a
cutter), so `arrays_of` finds nothing and still pays the full scan.

The worker is the real one. `serve.main()` runs with the session, model, export and `json` calls wrapped in
timers; nested calls count once, toward the outermost one. The client is a Python socket client that talks to it
as the app does: `hello`, `open`, then `sync` with the whole op list. Each op was sent as "do" (the 601 ops plus
one), then "undo" (the 601 again), ten times. The first two of each are warm-ups and are dropped. Every number
below is the median of the other 16 (two runs of 8). A run with the inner timers off matched within 1%: 481 ms
against 486 ms for "nothing", 517 against 522 ms for a push. The ops act on the last unit (`*_39`).

Scripts: `scratch/sync_probe/` in this worktree, copied to
`comitatus/04_Personal_Space/opus-coder/Code_Experiments/h262-sync-probe/`. They are `tworker.py` (the timed
worker; `PROBE_FIX=1` adds the two fixes), `client.py`, `all.sh`, `table.py` and `prof.py` (cProfile and FreeCAD
calls in one process).

## 1. Today, per op type (ms, medians of 16)

`rt`: round trip as the client sees it. `worker`: serve's `wall_ms`. `sync`: `Session.sync`, split into:
`ids+canon` (`IdRegistry.accept` and `canon` over all 601 ops), `undo+rc` (FreeCAD `undo` and the recompute after
it), `handler` (the `op_*` method, with its own recomputes), `refit` (`plane_fit.refit_inputs` and
`refit_changed`), `rc+check` (the recompute in `Model.apply` and the State scan). `export` is split into `stock`
(`snapshot`), `arrays` (`arrays_of`), `meshes` (`board_mesh_file`: key hash, exists, a write when changed),
`entry` (cache misses) and `rest` (`grain_world` and `shape_key` building the cache key, the dicts). `dumps` is
`json.dumps` of the reply (~361 KB). `sock+parse` is the socket plus the client's `json.loads` (3.3 ms of it).

| op | phase | rt | worker | sync | ids+canon | undo+rc | handler | refit | rc+check | export | stock | arrays | meshes | entry | rest | dumps | sock+parse |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| nothing | | 486 | 476 | 9 | 8 | 0 | | | | 465 | 248 | 186 | 5 | 0 | 23 | 5 | 5 |
| push/pull, plain board | do | 522 | 513 | 43 | 8 | 0 | 24 | 6 | 4 | 465 | 246 | 185 | 10 | 1 | 23 | 5 | 5 |
| | undo | 495 | 485 | 14 | 8 | 4 | | | | 465 | 247 | 186 | 9 | 1 | 23 | 5 | 5 |
| push/pull, board with a cut run (Q18) | do | 573 | 563 | 64 | 8 | 0 | 45 | 6 | 4 | 494 | 246 | 186 | 30 | 5 | 26 | 5 | 5 |
| | undo | 526 | 517 | 18 | 8 | 8 | | | | 495 | 248 | 186 | 29 | 5 | 26 | 5 | 5 |
| move | do | 498 | 488 | 24 | 8 | 0 | 5 | 6 | 4 | 461 | 246 | 184 | 8 | 0 | 22 | 5 | 5 |
| | undo | 489 | 479 | 12 | 8 | 3 | | | | 459 | 246 | 184 | 8 | 0 | 22 | 5 | 5 |
| copy | do | 502 | 493 | 26 | 8 | 0 | 6 | 6 | 4 | 462 | 246 | 184 | 9 | 1 | 22 | 5 | 5 |
| | undo | 488 | 478 | 13 | 8 | 4 | | | | 461 | 246 | 183 | 9 | 0 | 22 | 5 | 5 |
| array (3 copies) | do | 503 | 493 | 24 | 8 | 0 | 5 | 6 | 4 | 464 | 247 | 190 | 5 | 0 | 22 | 5 | 5 |
| | undo | 486 | 476 | 14 | 8 | 4 | | | | 459 | 248 | 184 | 5 | 0 | 22 | 5 | 5 |
| rect on a face | do | 494 | 485 | 24 | 8 | 0 | 4 | 6 | 4 | 457 | 247 | 184 | 5 | 0 | 22 | 5 | 5 |
| | undo | 484 | 474 | 13 | 8 | 3 | | | | 458 | 247 | 184 | 5 | 0 | 22 | 5 | 5 |
| hole (through push of that rect) | do | 519 | 509 | 42 | 7 | 0 | 24 | 6 | 4 | 462 | 245 | 182 | 12 | 1 | 22 | 5 | 5 |
| | undo | 497 | 488 | 23 | 7 | 14 | | | | 462 | 246 | 183 | 10 | 1 | 22 | 5 | 5 |
| paint | do | 499 | 489 | 23 | 8 | 0 | 3 | 6 | 4 | 462 | 247 | 184 | 10 | 0 | 23 | 5 | 5 |
| | undo | 491 | 481 | 13 | 8 | 4 | | | | 464 | 247 | 185 | 10 | 0 | 23 | 5 | 5 |
| hide | do | 515 | 505 | 25 | 7 | 0 | 2 | 6 | 7 | 476 | 247 | 184 | 18 | 3 | 24 | 5 | 5 |
| | undo | 505 | 494 | 16 | 8 | 7 | | | | 475 | 247 | 184 | 18 | 3 | 24 | 5 | 5 |

The columns of `sync` don't add up to it exactly: `show_as_hidden` (1 to 2 ms) is in `sync` and has no column.
No op failed.

### Ranked, today (share of a typical 500 ms round trip)

| # | cost | ms | share | FreeCAD call that costs |
|---|---|---|---|---|
| 1 | `stock_frame` for cut and mirrored boards | 246 | 49% | `Shape.Faces`, `Face.Surface`, `Face.ParameterRange`, `normalAt`, `valueAt` in `planar_faces`; 3.0 ms per mirror, 2.2 or 0.7 ms per board with cuts (by how many features it has), 0.04 ms per plain linked copy |
| 2 | `row` (`arrays_of`) for every board | 184 | 37% | `getattr(obj, "SSRole")` on all 1,845 objects, once per board |
| 3 | the rest of `export` (cache keys: `grain_world` 12 ms, `shape_key` 3 ms; dicts) | 22 | 4% | `Placement.Rotation.multVec`, `Shape.hashCode` |
| 4 | the op itself: handler, refit, recompute, check | 10 to 60 | 2 to 11% | the op's features; `doc.recompute()` is ~2 ms on a clean document |
| 5 | `ids+canon` over all 601 ops | 8 | 2% | none (Python) |
| 6 | meshes (one changed board) | 5 to 30 | 1 to 5% | `Shape.tessellate`, `Edges`/`discretize` |
| 7 | JSON encode, socket, parse | 10 | 2% | none |

## 2. The gap between 22 ms and 480 ms

The snapshot probe timed `Session.sync` only. Here `sync` is 9 to 64 ms, with a median of ~24 ms for a "do", the
same as its 22 ms. The other ~460 ms is `export`, which runs after `sync` in `serve.run_sync` on every reply, and
rebuilds both costs above for all 200 boards whatever the op touched. JSON and the socket add only ~10 ms, even
with 361 KB of boards in the reply (H257).

The fixture is small enough to hide this. Its 5 boards cost 5 × (3 ms + 0.04 ms) at most.

## 3. Q18: do booleans along a chain dominate?

**Not on this model.** Pushing the face of a board that has a pin row (a cut run: Part::Cut of a compound of
cutters, A22b) costs 45 ms in the handler against 24 ms on a plain board. Re-meshing it and its mirror costs
another 30 ms. That's 75 of 573 ms. FreeCAD's recompute after the op is local: 4 ms for the whole `rc+check`.
Each board here has at most two booleans, because cut runs share one boolean (A22b). Q18's long chains (24 cuts:
358 ms) only show on a board cut many times with other ops in between. After the fix below, this push is the
slowest op at 145 ms, and its boolean is a third of that.

## 4. The two fixes, tried

Both are probe-only patches in `tworker.py` (`PROBE_FIX=1`), shaped as they would go in `Session.export`:

- **Cache `stock_frame` per board**, keyed by `shape_key(obj)` (it changes when any feature recomputes or a
  placement moves), plus the board's `Label`, the tip's name, and `SSReverse`, `SSAxis`, `SSFitResult` and
  `SSStock`. These are the non-geometric things `snapshot` reads. In the app it belongs in `_ENTRY_CACHE`'s entry,
  with those extra reads added to its key.
- **Build the array index once per export.** One pass over `doc.Objects` collects array holders by `SSSource`.
  `row` then reads it. `arrays_of`'s other callers (move, deletion) can keep the scan, which they pay once per op.

FreeCAD first: 1.1.4's `doc.findObjects(Type="App::Placement")` filters in C++ and takes 0.02 ms, against 1.5 ms
for the Python scan. It's a cheaper way to build the index, but the index matters more than which call builds it.
For `planar_faces` there's no cheaper 1.1.4 call that gives the face list: every route goes through `Shape.Faces`
and a per-face `Surface`. So cache rather than look for one.

With both, medians of 16 (two runs of 8, load 4.9 to 6.4):

| op | phase | rt today | rt with both | export today | export with both | stock | arrays |
|---|---|---|---|---|---|---|---|
| nothing | | 486 | **55** | 465 | 32 | 248 → 5 | 186 → 1.5 |
| push/pull, plain | do / undo | 522 / 495 | **92 / 64** | 465 | 36 | → 5 | → 1.2 |
| push/pull, cut run | do / undo | 573 / 526 | **145 / 100** | 494 | 68 | → 10 | → 1.2 |
| move | do / undo | 498 / 489 | **71 / 60** | 461 | 33 | → 4 | → 1.3 |
| copy | do / undo | 502 / 488 | **75 / 64** | 462 | 35 | → 4 | → 1.3 |
| array | do / undo | 503 / 486 | **69 / 59** | 464 | 30 | → 4 | → 1.3 |
| rect | do / undo | 494 / 484 | **67 / 57** | 457 | 30 | → 4 | → 1.3 |
| hole | do / undo | 519 / 497 | **96 / 74** | 462 | 38 | → 5 | → 1.2 |
| paint | do / undo | 499 / 491 | **73 / 65** | 462 | 36 | → 4 | → 1.3 |
| hide | do / undo | 515 / 505 | **90 / 82** | 476 | 51 | → 8 | → 1.3 |

The board lists, without mesh file names, were identical with and without the fixes on every one of the 190
syncs in both pairs of runs. The cache was only exercised by these ten op types, though. The app job should add a
check that `stock_frame` follows a fit, a rename and an undo past a fit (`97_plane_fit_refit.py` and
`98_plane_fit_identity.py` already make those steps).

## 5. After that, what's left (~55 to 95 ms)

In order, for a later job if 60 ms isn't fast enough:

- **The op itself, 10 to 60 ms.** It's the real work and stays.
- **Export's cache keys, ~20 ms.** `grain_world` runs for every board only to build `_ENTRY_CACHE`'s key (12 ms).
  Keying on `shape_key` and `material_of` first, and computing the grain only on a miss, would save most of it.
  Whatever the grain reads (`SSGrain`, the board's axes) would then have to join the key; check that first.
- **`ids+canon`, 8 ms.** `canon` and `IdRegistry.accept` run over all 601 ops on every sync. Remembering the
  canon of the already-applied prefix would save most of it. This grows with the length of the op list, not the
  number of boards.
- **Refit, 6 ms per op.** `refit_inputs` and `refit_changed` walk every body on every op, fitted or not.
- **JSON and the socket, ~10 ms.** That's 361 KB per reply. The window's own parse of it is H261's question.

## For the next job

One job: in `worker/session.py` `export`, move `stock_frame` into the cached entry (with the extra key fields
above), and compute `row` from one index per export. Two files (`session.py`, maybe `assembly.py` for a helper),
no protocol change, the board list unchanged. Its check: a 200-board sync that changes nothing replies in under
100 ms, and the scenario's `stock_frame` checks still pass after fits, renames and undo.
