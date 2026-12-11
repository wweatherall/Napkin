# After Phase 1: did it help? (T329, H452)

2026-12-11, Claude. The architecture plan's measure after Phase 1: H261's frame probe, H262's sync probe and H263's
job counts, rerun on main `d403bf2a` (Phase 1 = H435, H436; Phase 2a's Push/Pull and Move = H437, all merged).

Rerun after Phases 2a, 3a, 3b: `phase-3-measure.md` (H477).

## The short answer

**Phase 1 did what it was for on the job side, and cost nothing you'd feel on the window side.** Fewer jobs queue
behind `main.gd` (25 in H263's span, 11 from H264 to H436, 2 since), and fewer viewport jobs change it (54% before
H264, 31% after H350, 3 of 8 since Phase 1). The queue has moved, as "one state" says it should, to `document.gd` and
`presenter.gd`: 6 of the 7 jobs queued since Phase 1 that share a file with their blocker share `document.gd`, 5
`presenter.gd`.

The window is faster than in H261 where Phase 0 aimed (the first Push/Pull's draft 200 → 11 ms, a reload's answer
89 → 63 ms), and slower where features have since added per-board work: a Push/Pull's answer frame is 37 ms (was 21),
still under the 50 ms you'd notice. A sync that changes nothing is **133 ms** on 200 boards: H265 took it from 486,
but not to H262's predicted 55, because new per-board work landed in every sync since (level paths, ties, ghost
meshes; section 2).

Touches misses went **up**, from 47% of jobs to 61%. That is not Phase 1's doing (it rose before Phase 1 began), and
Phase 1's own jobs missed the files Phase 1 moved code between.

**Order of what's next: unchanged.** 2a's four tool jobs (H453–H456) and 3a (H457, H458) all touch `document.gd` and
`presenter.gd`, so they run one after another whatever the order; with Pace one at a time that costs nothing. Two
things could go beside them without sharing a listed file: **3b (H459)**, whose Touches share only `main.gd` with
H457, and a **worker-only sync job** (section 2's three fixes, ~60 ms of the 133).

## How it was measured

Apple M1, 16 GB, Godot 4.6 (Compatibility), FreeCAD 1.1.4, the same 200-board, 601-op model as H261 and H262
(H261's `build_fixture.py` from the H254 generator). The hopper wasn't idle: Codex's H449 was in progress throughout
(its tests had the load at 158 when I started; I waited for it to fall before timing). **1-minute load 5.9 to 11.3 for the frame runs (one run went to 26), 6.0 to
12.5 for the sync runs**: about H262's (4.8 to 6.7), lower than H261's (9 to 21). Frame probe: three full runs and
three one-push runs, as `all.sh` does, twice (the second set with the answer-path timers added); section 1's first table gives the medians of the first set's full runs. Sync probe: two runs of eight
syncs per op type after two warm-ups (medians of 16), plus a run with the inner timers off, which matched within 4%
(128 against 133 ms for "nothing", 212 against 209 for a push).

Where the timing points moved (both probes' READMEs say the same):

- **Frame probe** (`probes/H261-frame-probe/timing-points.patch`, regenerated against `d403bf2a`). H261 timed the
  answer inside `history._on_synced` and `_on_boards_read`, which are gone. The answer is now split along its new
  path: `document.on_sync_reply` (`a_record`: `_record_answer`; `a_answered`: the `answered` signal;
  `a_history_changed`) → `main._on_answered` (`a_apply_answer`, `a_level_paths`) → `history.apply_answer`
  (`b_show_answer`, `b_reconcile`, `b_settle`) → `presenter.show_answer` (`prepare`, `cuts`, `attach`, `ghosts_ties`,
  `remember`, and H261's `mesh` and `build` in `_build_board`). The Push/Pull draft is now drawn by
  `presenter.draw_prediction` (2a), so "draft visible" is marked there instead of in `push_tool.gd`. Undo's marks
  moved with `history.undo`; `document.undo` is now a history-tree restore, so H261's `u_remove_op`/`u_op_removed`
  points have nothing to time. JSON decode and the socket handler stay in `worker_client._drain`, plus `check` for
  the H282 message check that now runs there (under 0.1 ms).
- **Sync probe** (`probes/H262-sync-probe/tworker.py`). Export's parts moved to `export.py` and
  `Session.frames_and_rows` (H265). Timers now wrap `cached_snapshot` (was `stock_snapshot`), `row_of` and
  `row_sources` (were `arrays_of`), and the parts added since: `ghost_mesh_file`, `_collect_ties`,
  `empty_row_slots`, `drawing_owners` and `ModelNames.paths` (`level_paths`, in `serve.run_sync`, outside export).
  `world_shape` became a classmethod. H262's `PROBE_FIX` patch is gone: H265 put it in the app.

## 1. Frame times (H261's probe)

ms, median of three full runs; "first draft" is from the action to the first frame that shows it.

| Case | First draft: H261 → now | Longest frame: H261 → now | Frame that takes in the answer: H261 → now |
|---|---|---|---|
| Open | 4,500 → 4,892 | 365 → **486** (the window's first draw, before any model) | 247 → 275 |
| First Push/Pull | **200 → 11** | 189 → 38 | 20 → 38 |
| Later Push/Pull | 12 → 11 | 21 → 38 | 21 → 36 |
| Undo from the cache, first | 45 → 34 | 45 → 35 | 14 → 27 |
| Undo from the cache, again | 21 → 24 | 20 → 28 | 15 → 26 |
| Undo past the cache | 10,900 → **16,484** | 61 → 60 | 61 → 60 |
| Reload after FreeCAD saved | 5,000 → 5,241 | 89 → 63 | 89 → **63** |

The answer frames, split (H261's columns; now's "handler: rest" is the answer path below the table):

| Answer | Bytes | JSON decode | Handler: mesh files | Handler: building nodes | Handler: putting on screen | Handler: rest | Drawing | Whole frame |
|---|---|---|---|---|---|---|---|---|
| Open, H261 | 361 K | 6 | 9 | 35 | 3 | 9 | 176 | 247 |
| Open, now | 478 K | 9 | 13 | 40 | 4 | 16 | 190 | 275 |
| Push/Pull, H261 | 361 K | 6 | 0 | 1 | 2 | 8 | 2 | 21 |
| Push/Pull, now | 479 K | 9 | 0 | 1 | 4 | 16 | 5 | 38 |
| Undo past the cache, H261 (200 built) | 361 K | 6 | 9 | 25 | 3 | 10 | 4 | 61 |
| Undo past the cache, now (82 built) | 475 K | 9 | 5 | 17 | 4 | 17 | 4 | 60 |
| Reload, H261 (200 built) | 391 K | 7 | 11 | 24 | 4 | 35 | 3 | 89 |
| Reload, now (2 built) | 635 K | 13 | 0 | 1 | 6 | 38 | 3 | 63 |

The handler along the new answer path (second set of runs, load 5.5 to 5.7, medians of three; they agree with the
first set within 2 ms):

| Answer | Handler | `_record_answer` | `show_answer` (of it: build, mesh files, attach, remember) | reconcile + settle | level paths | other |
|---|---|---|---|---|---|---|
| Open | 68 | 2.5 | 60 (38, 11, 5, 2.4) | 2.2 | 1.0 | 2 |
| Push/Pull | 21 | 3.2 | 8.7 (0.6, 0.3, 2.3, 1.9; prepare 1.5, cuts 0.9) | 2.5 | 3.7 | 2 |
| Undo from the cache (answer) | 14 | 3.0 | 0 (already on screen) | 3.8 | 4.0 | 3 |
| Undo past the cache | 42 | 3.7 | 30 (16, 4, 3.6, 2.0) | 2.4 | 3.1 | 3 |
| Reload | 42 | – | 12 | – | 2.0 | 28 (reload's own setup in `apply_answer` 16; outside `answered` 12) |

The cached undo's long frame is the key press, as in H261: 38 ms, of which `history.undo` → `document.undo` (the
tree restore) takes 26 the first time and 20 after; putting the remembered boards back is 3 of that, sending the
sync 2.4. H261 had 28 ms here in the first `sync_started`.

- **What Phase 0 fixed stayed fixed.** H266's warm-up holds: the first draft is 11 ms, every run. Content-named mesh
  files mean a reload builds 2 boards, not 200, and an undo past the cache 82. The price of the warm-up is the
  window's first frame (486 ms, before the model arrives; H261's trial predicted it).
- **What grew is the answer's handling, not one thing in it.** On a Push/Pull, 16 ms of the handler is spread over
  per-board passes added since H261, none above 4 ms. The answer itself is 32% bigger (361 → 478 KB), so its decode
  went from 6 to 9 ms. Nothing here is felt yet; on 400 boards it would be.
- **Undo past the cache takes 16.5 s, against 10.9.** That is FreeCAD's rebuild in the worker (the window's frame
  is the same 60 ms), so it isn't Phase 1's. Worth its own look: it's the slowest thing you can do with one key.
- **Phase 1 itself changed little here.** Its point was one ordered path for the answer; the path now has seven named
  steps, which made this split easy to put in.

## 2. Sync times (H262's probe)

Round trip as the client sees it, ms, medians of 16. "H262 fix" is H262's estimate with its two fixes, which H265
then put in.

| Op | H262 today (before) | H262 fix (estimate) | Now |
|---|---|---|---|
| nothing | 486 | 55 | **133** |
| Push/Pull, plain board, do / undo | 522 / 495 | 92 / 64 | 209 / 156 |
| Push/Pull, a cut run, do / undo | 573 / 526 | 145 / 100 | 272 / 211 |
| move | 498 / 489 | 71 / 60 | 178 / 148 |
| copy | 502 / 488 | 75 / 64 | 182 / 147 |
| array (3 copies) | 503 / 486 | 69 / 59 | 189 / 148 |
| rect on a face | 494 / 484 | 67 / 57 | 173 / 146 |
| hole | 519 / 497 | 96 / 74 | 229 / 174 |
| paint | 499 / 491 | 73 / 65 | 176 / 153 |
| hide | 515 / 505 | 90 / 82 | 186 / 166 |

Where a sync that changes nothing spends its 133 ms now (worker timers, medians of 8):

| Part | ms | New since H262? |
|---|---|---|
| `level_paths` (`ModelNames.paths`, in `run_sync`) | 17 | yes |
| ties: `_collect_ties` in `sync` and again in `export` | 9 + 7 | yes |
| `grain_world` for every board's cache key | 15 | no (H262 section 5: 12) |
| stock frames (`cached_snapshot`, all cache hits) | 14 | was 5 with the fix |
| `ids+canon` | 6 | no (8) |
| `shape_key` | 6 | no |
| mesh and ghost mesh file checks | 7 + 6 | ghosts yes |
| `empty_row_slots`, `drawing_owners`, `bodies` | 5 + 3 + 5 | yes, partly |
| JSON encode, socket, parse | 13 | no (10) |
| the rest of `sync` (undo, recompute, State scan) | 9 | |

- **H265 worked: 486 → 133.** The two costs H262 found (246 and 184 ms) are 14 and 2 ms now.
- **The gap to H262's 55 is new per-board work in every reply**, mostly from features since (U07's level paths,
  the ties, the ghost meshes): about 45 ms of it didn't exist when H262 measured. Each was cheap on the 5-board
  fixture.
- **Cheapest next, worker only (one job, no window file):** cache `level_paths` on the ops key (17 ms); collect the
  ties once per sync and hand them to export (7 to 9 ms); key `_ENTRY_CACHE` on `shape_key` and the material before
  computing the grain (H262 section 5, ~12 ms). About 35 to 40 ms, so a no-change sync near 90 ms.

## 3. Job friction (H263's counts)

Recounted by `probes/H452-measure-phase-1/friction.py` (same sources and rules as H263's scripts; "then" recounted
the same way, so it differs slightly from H263's own figures). Spans by job number: H001–H263 is H263's; H264–H436
runs from Phase 0 to the end of Phase 1; H437 on is after Phase 1 (only 11 merged jobs, so read it as a hint).

**Touches misses** (jobs with a predicted Touches list, `docs/metrics/jobs.jsonl`):

| Span | Jobs | Missed any file | Missed a file beyond records and maps | Median recall |
|---|---|---|---|---|
| H001–H263 | 212 | 100 (47%) | 70 (33%) | 1.00 |
| H264–H436 | 172 | 105 (61%) | 103 (59%) | 0.78 |
| H437 on | 11 | 7 (63%) | 7 (63%) | 0.80 |

Most missed, H264–H436: `test_tool_context.gd` 12, `BOARD.md` 11, `tool_context.gd` 10, `test_op_contracts.py` 10,
`main.gd` 9, `serve.py` 9. Since Phase 1: `docs/protocol.md` 3, `history.gd` 2, `main.gd` 2, and the history panel's
files. The "Touches built by a tool" item beside the phases hasn't been done; this is the measure that says it's due.

**Queued behind another job** (first `Status: queued (after …)` in `docs/handoff/`):

| Span | Queued | Sharing a file with the blocker | Behind `main.gd` | Median wait behind `main.gd` | Most shared files |
|---|---|---|---|---|---|
| H001–H263 | 76 | 65 | 25 | 2.1 h | main.gd 25, protocol.md 17, ARCHITECTURE.md 11, serve.py 10 |
| H264–H436 | 53 | 42 | 11 | 4.2 h | main.gd 11, serve.py 8, protocol.md 8, CLAUDE.md 7 |
| H437 on | 9 | 7 | 2 (H458, H459) | (not taken yet) | **document.gd 6, presenter.gd 5**, CLAUDE.md 2, main.gd 2 |

Waits include nights and are not time lost (H263). Overlaps the take-time check refuses (as H450 and H451 were
passed over for H449 today) are still not recorded anywhere.

**Jobs that changed the shared window files** (merged jobs in the metrics):

| Span | Jobs | App jobs | main.gd | history.gd | presenter.gd | document.gd |
|---|---|---|---|---|---|---|
| H001–H263 | 225 | 133 | 59 | 6 | 26 | 21 |
| H264–H436 | 172 | 119 | 38 | 9 | 19 | 23 |
| H437 on | 11 | 10 | 3 | 2 | 4 | 3 |

Of viewport jobs only: main.gd was changed by 13 of 24 in H190–H263, 23 of 41 in H264–H350, 15 of 49 in
H351–H436, and 3 of 8 since. Sizes before Phase 1 → now: main.gd 1,208 → 1,223 lines, history.gd 329 → 314,
presenter.gd 1,321 → 1,357, document.gd 1,024 → 1,064 (H261's day: 927, 208, 610, 673).

## Verdict

- **Did Phase 1 help?** Yes, for what it aimed at: one ordered path for an answer, and main.gd out of most jobs'
  way. It wasn't a speed step and didn't cost speed; the speed came from Phase 0 and was partly eaten by features
  since, in the worker more than the window.
- **The order of 2a's tools, 3a, 3b stays.** The two new shared files will chain H453–H458 one after another, which
  Pace does anyway. If Pace goes back to several at once, run **H459 beside the 2a chain**, and expect the chain to
  be the queue.
- **Two things to add, neither blocking:** a worker job for the no-change sync (section 2's three caches, ~133 →
  ~90 ms), and the Touches tool (61% of jobs miss a file). And one to look at: undo past the cache got 5 s slower.
