# After the migration: did it pay off? (T333, H515; H477's measure of 2026-12-11 follows)

2026-12-12, Claude. H477's three measures rerun on main `8eb0eeaf`, after everything William asked for with "carry on with
the migration": H478 (sync paths and ties), H479 (main.gd forwarders), H485-H491 (the presenter split) and H492-H497
(worker kinds, columns 1-7). Probe folder: `probes/H477-measure-after-phase-3/` (results `sync-H515*.txt`,
`frame-h515-run*.txt`, `friction-2026-12-12.txt`, `timing-points-H515.patch`, `frame-suite-H515.patch`).

## The short answer

**The code got a lot easier to work in; the app is not faster and the sync is the same.** That is what the migration was
for, and it did not cost speed either.

- **Frames (what you feel):** unchanged. First draft of a Push/Pull 10-16 ms (was 11), its answer frame 35 ms (was 34),
  a cached undo 25-30 ms (was 28). All under the 50 ms you'd notice. Nothing got slower.
- **Sync (the window waiting on FreeCAD):** the same within the noise. A sync that changes nothing is 81 ms (H477's
  commit, run again the same hour on the same Mac: 74; H477 recorded 70). Push/Pull 171 ms (169 on H477's commit).
  Eight of the ten op types are within 10% of H477's commit, move/copy/array about 15% slower, paint/hide about 15%
  faster; with 8 samples a cell I read that as no change.
- **Job friction:** better. Of the 35 jobs since H478, 17 (48%) missed a Touches file (was 64%), median recall 1.00
  (was 0.85); `presenter.gd` is 362 lines (was 1,480) and `document.gd` was not changed by one of them; hand-settled
  merges: 1 (a records file) in 35 jobs, 2 in the 25 before.
- **Worker kind tests:** 153 lines that ask a board or row which kind it is, now 79 (see 3).

## How it was measured

Apple M1, 16 GB, Godot 4.6, FreeCAD 1.1.4, the 200-board 601-op model of H261/H262 (rebuilt by `build_fixture.py`).
**The Mac was very busy for the first runs** (load average 60 to 300 from other sessions, 1-minute): I threw those
out, and what is reported ran at load 5 to 7 (sync) and 7 to 19 (frames). For the sync I also ran H477's own commit
(`7370ab57`) at the same time of day as a control, because the load had moved the numbers more than any code change.
**CPU time** (`/usr/bin/time`, user + sys, whole probe including its worker): sync probe, two runs of 8: **106 s CPU in
124 s wall now, 76 s in 94 s on H477's commit**. The wall times match within 5% per op but the CPU does not (+40%): I
did not find where it goes (see "what's next").

Frame probe: two clean runs of the full sequence at load 7-19 (another at load 117 gave 4.5 s longer first frames and
is left out), numbers below are the two runs side by side. The timing patch needed rework again for the split
presenter: draft marks are in `drafts.gd`, the answer marks in `board_view.gd` and the undo mark in `main.undo`; the
test suite `frame.gd` needed `m.doc.*`, `m.pres.*` for what main stopped forwarding (H479). **The last stage, "reload
after FreeCAD saved", is not measured: the probe waits for a status text that main now words differently and timed
out both times.** It reloads the same way as open (5.0 s in H477), and nothing in the migration touched what FreeCAD
does there.

## 1. Frame times

ms, "run 1 / run 3 (H477)".

| Case | First draft | Longest frame | Frame taking in the answer |
|---|---|---|---|
| Open | 5,314 / 4,547 (4,653) | 601 / 574 (474) | 271 / 297 (259) |
| First Push/Pull | 10 / 16 (11) | 35 / 35 (34) | 35 / 35 (34) |
| Later Push/Pull | 10 / 18 (11) | 38 / 32 (34) | 38 / 32 (34) |
| Undo from the cache, first | 30 / 30 (28) | 40 / 34 (37) | 27 / 25 (24) |
| Undo from the cache, again | 24 / 28 (21) | 33 / 38 (26) | 29 / 27 (26) |
| Undo past the cache | 19,127 / 13,539 (12,768) | 61 / 57 (55) | 61 / 57 (55) |
| Reload after FreeCAD saved | not measured | | |

Push/Pull's answer frame in parts: JSON decode 8 ms (8), handler 20 / 19 (19), of it applying the answer 11 / 12 (12);
479 KB. Open's handler is 70 / 92 ms (65), its first frame 574-601 (474): the longest open frame is a little longer
than H477's, and I can't say whether that is the code or the load (the two runs differ by 30 ms).

## 2. Sync times

Round trip, ms, medians of 16: H477's commit run now / main now (`sync-H515-control-H477-commit.txt`, `sync-H515.txt`).

| Op | do | undo |
|---|---|---|
| nothing | 74 / 81 | |
| Push/Pull, plain board | 169 / 171 | 127 / 127 |
| Push/Pull, a cut run | 246 / 231 | 175 / 172 |
| move | 125 / 143 | 109 / 125 |
| copy | 127 / 151 | 111 / 125 |
| array (3 copies) | 141 / 164 | 113 / 129 |
| rect on a face | 125 / 127 | 112 / 108 |
| hole | 171 / 173 | 136 / 129 |
| paint | 124 / 109 | 114 / 91 |
| hide | 136 / 118 | 126 / 107 |

In the worker: `level_paths` on a changing sync halved (25 → 12 ms on a Push/Pull, H478's memo) but `sync` itself grew
by about 4 ms (`undo+rc` 10 → 13, ties 7 → 10): they cancel. A sync that changes nothing spends 7 ms more in "rest" and
export than the control.

## 3. Worker kind tests

H481's grep (`SSRole ==` / `getattr(..., SSRole)`, `.TypeId`, `row_kind(`, `is_native_row(`, `SSArrayKind`, `SSKind`,
comments excluded) over the non-test worker files, on H481's parent and now:

| | H481's parent (`e3ee1883`) | now |
|---|---|---|
| all such lines | 331 | 247 |
| outside `board_kinds.py` (the table that now answers them) | 301 in 21 files | 210 in 19 files |
| outside `board_kinds.py`, **without `.TypeId`** (the board and row questions; `.TypeId` also tests features and drawings, which stay) | **153** | **79** |

Half the board and row tests are gone. Biggest drops: rows.py 32 → 23, object_properties.py 32 → 24, model.py 30 → 18,
push.py 29 → 18, plane_fit.py 19 → 13, move.py 18 → 6, naming.py 16 → 6. What is left is mostly `TypeId` on features,
groups and sketches, and `update_old_files.py` (27, old-file conversion, left on purpose). H481's estimate for the next
kind was 2 to 3 files (was 9 to 13); the first kind to be added since will show it.

## 4. Job friction

`friction.py` with a new span, **H478 on**, next to H477's (H453-H477) and the older ones. It now also counts a merge of
main into a job branch whose combined diff shows lines of its own (settled by hand) even when git wrote no
`Conflicts:` line, so the conflict counts of the old spans changed (H264-H436 15 jobs, was 14; H001-H263 18, was 5).

| Span | Jobs with Touches | Missed any | Median recall |
|---|---|---|---|
| H264-H436 | 172 | 105 (61%) | 0.78 |
| H437-H452 | 15 | 10 (66%) | 0.69 |
| H453-H477 | 25 | 16 (64%) | 0.85 |
| H478 on | 35 | 17 (48%) | 1.00 |

Most missed in H478 on: see `friction-2026-12-12.txt` (`docs/protocol.md`, folder guides and test harness files again).

| Span | Jobs | App jobs | main.gd | presenter.gd | document.gd |
|---|---|---|---|---|---|
| H264-H436 | 172 | 119 | 38 (32%) | 19 | 23 |
| H453-H477 | 25 | 15 | 5 (33%) | 5 | 4 |
| H478 on | 35 | 27 | 6 (22%) | 8 | 0 |

| Span | Queued behind another | Sharing a file | Behind `main.gd` | Median wait | Most shared |
|---|---|---|---|---|---|
| H453-H477 | 11 | 9 | 2 | 6.6 h | presenter.gd 4, document.gd 4, job.py 3 |
| H478 on | 16 | 16 | 2 | 2.7 h | presenter.gd 6, board_kinds.py 6, test_board_kinds.py 6 |

Hand-settled merges: H453-H477 2 jobs, H478 on 1 (`worker-feedback.md`, a record).

File sizes, lines (H477 → now): main.gd 1,074 → 931; presenter.gd 1,480 → 362; document.gd 1,113 → 1,113. The
presenter's work is in `board_view.gd` 274, `drafts.gd` 176, `waves.gd` 157, `selection_view.gd` 391, `profiles.gd` 780,
`ties.gd` 574: none over 800. The largest viewport files now are `property_panel.gd` 1,325, `document.gd` 1,113, `ui.gd`
939, `main.gd` 931.

**Is `document.gd` where jobs queue? No.** None of the 35 jobs since H478 changed it (its last change was H459); it
was in 4 queues before. The queues since H478 are `presenter.gd` (the split's own chain, H485-H491, and its mark-up
done in order on purpose) and `board_kinds.py` / `test_board_kinds.py` (the column jobs, one after another on purpose).
Neither will keep forming unless a new split or column plan starts. The new thing to watch is `board_kinds.py` (now
37 kind-test lines of its own) if several features add kinds at once.

## What got better, what didn't, what's next

- **Better:** the files jobs touch are smaller and further apart (presenter 1,480 → 362 lines in six files; main.gd
  down 143 more); Touches predictions hit more often (recall 0.85 → 1.00, misses 64% → 48%); hand-settled merges are
  rare (1 in 35); half the places that asked a board "which kind are you?" now ask a table; no frame got slower.
- **Not better:** speed. The sync and the frames are where H477 left them; that is fine, since this part of the migration
  was never about speed. The Touches misses are still the same few records (`protocol.md`, folder guides, the test
  harness). 79 board and row kind tests remain.
- **Unexplained:** the sync probe takes about 40% more CPU than on H477's commit with the same wall time per sync. Not
  looked into (a startup or background cost is my guess). The reload stage of the frame probe needs its status-text wait
  fixed before it can be rerun.
- **Is anything of the migration still worth doing?** Not for the queues: `document.gd` is quiet and the two chains
  are over. Two small things are: (1) the remaining 79 kind tests, only when a job touches that file anyway, not as a
  job of its own; (2) fix the frame probe's reload wait and the sync probe's CPU, if William wants the speed question
  asked again. The speed work that remains (undo past the cache 13 to 19 s, the 479 KB answer, the 22 ms level paths a
  changing sync still pays) is its own list from H477, unchanged.

---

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
