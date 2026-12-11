# After Phases 2a, 3a and 3b: did they help? (T329, H477)

2026-12-11, Claude. H452's three measures (H261's frame probe, H262's sync probe, H263's job counts, see
`phase-1-measure.md`) rerun on main `7370ab57`, after 2a (H453-H456: the drawing tools replay their drafts), 3a
(H457, H458: model transitions and reply routing move to their owners, `history.gd` is gone) and 3b (H459:
properties controller), with H464's three sync caches in. Probe, patch and results: `probes/H477-measure-after-phase-3/`.

## The short answer

**The sync got twice as fast; the window's frames are where they were; the job side is better in one place.**

- **Sync (the window waiting on FreeCAD):** a sync that changes nothing is **70 ms on 200 boards, was 133** (H464's
  caches, not the phases). A Push/Pull is 154 ms, was 209. Every op type fell by 25 to 50 ms.
- **Frames (what you feel):** nothing moved much. The first draft is still 11 ms, the Push/Pull answer frame 34 ms (was
  38), a cached undo 28 ms (was 34). All under the 50 ms you'd notice. Undo past the cache is 12.8 s, was 16.5: that is
  FreeCAD's rebuild and swings with how busy the Mac is, so read it as "not worse".
- **Job friction:** Touches misses did not improve (62% of jobs, was 61%; median recall 0.85, was 0.78). Jobs
  changing `main.gd` are 33% of app jobs (was 32% in H264-H436, 46% right after Phase 1): flat. The chain moved to
  `presenter.gd` and `document.gd` as predicted: 4 of the 9 queued jobs that share a file with their blocker share each.
  **Conflicts settled by hand: at least 2 in the 39 jobs since H437** (H456, H461, both on 2026-12-11, settled as "Merge main into" commits on the branch, which friction.py's merge-message pattern missed; correction by the integrator); 14 jobs in H264-H436.

## How it was measured

Apple M1, 16 GB, Godot 4.6 (Compatibility), FreeCAD 1.1.4, the same 200-board, 601-op model as H261/H262 (rebuilt by
H261's `build_fixture.py`). Load (1-minute): sync runs 3.3 to 4.1 (H452: 7.0 to 12.5, so these are cleaner); frame runs
5.3 to 12.2 (H452: 5.9 to 11.3, one run at 26). **CPU time** (probes/README.md): the whole sync probe took 86.6 s CPU
(user 80.8 + sys 5.8) in 103 s wall, the three frame runs 178 s CPU (user 152 + sys 26) in 170 s wall: both are mostly
the probe's own processes at full speed, so wall times here are close to CPU times and the comparisons hold. I did not
record CPU per stage; the per-stage figures are wall (frames) and the worker's own timers (sync).

Frame probe: three full runs, medians. The timing patch needed work again (the answer path changed in 3a/3b): the
answer is now timed in `worker_client._drain` (json, handler) and `main._on_answered` (`a_apply_answer`, `a_level_paths`);
`presenter.show_answer`'s `b_*` steps no longer exist as separate calls (they fold into `a_apply_answer`). Undo's marks
moved to `main.undo`. A first run timed out at the undo stage because the mark lived in the deleted `history.gd`: fixed,
rerun. The frame probe's one-push runs were not repeated (the full runs contain the pushes).

## 1. Frame times

ms, medians of three. "First draft" is from the action to the first frame that shows it.

| Case | First draft: H452 → now | Longest frame: H452 → now | Frame taking in the answer: H452 → now |
|---|---|---|---|
| Open | 4,892 → 4,653 | 486 → 474 | 275 → 259 |
| First Push/Pull | 11 → 11 | 38 → 34 | 38 → 34 |
| Later Push/Pull | 11 → 11 | 38 → 34 | 36 → 34 |
| Undo from the cache, first | 34 → 28 | 35 → 37 | 27 → 24 |
| Undo from the cache, again | 24 → 21 | 28 → 26 | 26 → 26 |
| Undo past the cache | 16,484 → 12,768 | 60 → 55 | 60 → 55 |
| Reload after FreeCAD saved | 5,241 → 5,002 | 63 → 59 | 63 → 59 |

The Push/Pull answer frame in parts (handler = the reply's whole handling): JSON decode 8 ms (was 9), handler **19 ms
(was 21)**, of it `a_apply_answer` 12 and level paths 2.5 (3.7), bytes 479 K. Open: handler 65 (68), of it building
the 200 boards 37. Undo past the cache builds 82 boards, as before. The window's first frame is still 474 ms (the
warm-up's price).

- **What got better:** a few ms in the handler, and the code that does it: 2a's drafts and 3a's reply routing didn't cost
  speed. A cached undo is 6 ms quicker to appear.
- **What didn't:** the answer is still 479 KB per Push/Pull on 200 boards (JSON decode 8 ms), and the handler still
  does 12 ms of per-board passes.

## 2. Sync times

Round trip as the client sees it, ms, medians of 16 (`probes/H262-sync-probe`, `res_h477_*`; worker log `worker_h477_*`).

| Op | H452: do / undo | Now: do / undo |
|---|---|---|
| nothing | **133** | **70** |
| Push/Pull, plain board | 209 / 156 | 154 / 118 |
| Push/Pull, a cut run | 272 / 211 | 212 / 167 |
| move | 178 / 148 | 131 / 113 |
| copy | 182 / 147 | 131 / 114 |
| array (3 copies) | 189 / 148 | 136 / 112 |
| rect on a face | 173 / 146 | 123 / 109 |
| hole | 229 / 174 | 173 / 135 |
| paint | 176 / 153 | 128 / 115 |
| hide | 186 / 166 | 136 / 127 |

Where a no-change sync spends its 70 ms now: export 47 (stock frames 13, mesh files 6, ghosts 5, the rest 18),
ids and canon 5, JSON and socket 12. The three costs H452 listed are gone from it: ties 15 ms → 0, the grain key
15 → 2, level paths 17 → 0.1. **A sync that changes something still pays 22 ms for level paths** (the memo misses
when the ops change) and about 6.5 ms for ties in `sync`: those are what is left of H452's list, ~28 ms.

## 3. Job friction

`probes/H452-measure-phase-1/friction.py` with a new span, **H453 on** (2a, 3a, 3b), next to H437-H452 (Phase 1's
aftermath) and the earlier ones.

| Span | Jobs with a Touches list | Missed any file | Missed beyond records and maps | Median recall |
|---|---|---|---|---|
| H001-H263 | 212 | 100 (47%) | 70 (33%) | 1.00 |
| H264-H436 | 172 | 105 (61%) | 103 (59%) | 0.78 |
| H437-H452 | 15 | 10 (66%) | 10 (66%) | 0.69 |
| H453 on | 24 | 15 (62%) | 14 (58%) | 0.85 |

Most missed since H453: `docs/protocol.md` 6, `viewport/tools/CLAUDE.md` 4, `test_tool_context.gd` 3, `tests/harness.gd` 3,
`main.gd` 2. (The suggester H466 landed in this span; I did not separate its effect: 24 jobs is few.)

| Span | Jobs | App jobs | main.gd | presenter.gd | document.gd | history.gd |
|---|---|---|---|---|---|---|
| H264-H436 | 172 | 119 | 38 (32%) | 19 | 23 | 9 |
| H437-H452 | 15 | 13 | 6 (46%) | 5 | 3 | 2 |
| H453 on | 24 | 15 | 5 (33%) | 5 | 4 | 3 (file now gone) |

| Span | Queued behind another | Sharing a file | Behind `main.gd` | Median wait | Most shared |
|---|---|---|---|---|---|
| H264-H436 | 53 | 42 | 11 | 4.2 h | main.gd 11 |
| H437-H452 | 2 | 2 | 0 | | document.gd 2 |
| H453 on | 11 | 9 | 2 (H458, H459) | 6.6 h | presenter.gd 4, document.gd 4, job.py 3 |

**Conflicts settled by hand** (merges of main into a job's branch that listed `Conflicts:`): H001-H263 5 jobs,
H264-H436 14, H437-H452 0, H453 on 0. Counted from git merge messages, so a conflict settled without a merge commit
isn't seen, and which files conflicted isn't extracted (the message format didn't give them to my pattern).

File sizes, lines: main.gd 1,223 → 1,074; presenter.gd 1,357 → 1,480; document.gd 1,064 → 1,113; history.gd 314 → gone.

## What got better, what didn't, what's next

- **Better:** a sync is about half as long (H464), conflicts by hand fell (14 jobs before, 2 since H437), main.gd shrank 150 lines and `history.gd`
  is gone, with no frame getting slower.
- **Not better:** Touches misses (6 in 10 jobs still miss a file; the same docs/protocol.md and tool files), and the
  queue still forms on two files: `presenter.gd` grew 123 lines and `document.gd` 49. 3b moved work out of main.gd, but
  main.gd is still touched by a third of app jobs.
- **Unchanged and worth a look:** undo past the cache (13 to 16 s, FreeCAD's rebuild); the 479 KB answer.
- **Next, in order:** (1) `level_paths` memo that survives a changed op list, plus ties once per sync: ~25 ms, worker
  only, no window file; (2) the Touches tool, now that H466's suggester exists, run at brief time; (3) split what is
  left of `presenter.gd` (1,480 lines) the way 3a split main.gd, if the queue still forms behind it.
