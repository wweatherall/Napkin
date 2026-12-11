### H452 — Window cleanup: measure Phase 1 (re-run the frame and sync probes, recount the job friction)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium

Kind: probe
Brief effort: files_read=6 questions=0 revisions=0 full=true

Completes: T329 (in part: the plan's measure after Phase 1)

References: `docs/proposals/architecture-plan.md`; T329; William, 2026-12-11: *"1. Do it. Then once it comes back: 2. Batch out the tools as you see fit. 3. Do 3a 4. Do 3b"*. The plan: *"Re-run H261's frame probe and H262's sync probe after Phase 1 and Phase 2: they are the measure of
whether it helped, along with H263's counts (jobs queued behind main.gd, Touches misses)."*

Phase 1 (H435, H436) and the first part of Phase 2 (H437, Push/Pull and Move) are merged.

Reading path: `docs/proposals/big-answer-frame-time.md` (H261) → `probes/H261-frame-probe/README.md`, `all.sh` →
`docs/proposals/sync-time-breakdown.md` (H262) → `probes/H262-sync-probe/all.sh` → `docs/proposals/job-friction.md`
(H263, how it counted).

Touches: probes/H261-frame-probe/, probes/H262-sync-probe/, docs/proposals/phase-1-measure.md (new). Added when it went on the board: probes/H452-measure-phase-1/ (new).

Request:
1. Re-run both probes on main as they were run (same fixtures, same machine, hopper idle if you can: say the load).
   Where the code they hook has moved (history.gd's `_on_synced` and `_on_boards_read` are gone: `document.answered`,
   `presenter.apply_answer`), move the timing points to the new places and say where.
2. Recount H263's measures over the jobs since it (H264 on): jobs queued behind main.gd, Touches misses (files
   changed outside Touches), and how many jobs touched main.gd, history.gd, presenter.gd.
3. Write `docs/proposals/phase-1-measure.md`: one table per measure, then and now, and a short plain verdict: did
   Phase 1 help, and does anything here change the order of what's next (the remaining tools of 2a, 3a, 3b)?

Checks:
- Both probes' own tables; `tools/TEST_YOUR_CODE_FAST.sh` if any probe file outside probes/ changed (it shouldn't).

Response — Claude (sonnet-coder, claude-walnut-1211-072021), 2026-12-11:

Branch `claude/h452-measure-phase-1`, commit `a82632f6`. Findings in `docs/proposals/phase-1-measure.md`.

- Both probes rerun on main `d403bf2a` with H261's 200-board, 601-op fixture, same Mac. Not idle: Codex's H449 was
  in progress (load 158 at the start); timed runs at load 5.5 to 12.5 (one frame run reached 26). Frame probe run
  twice (six runs each); sync probe two runs of 8 plus a timers-off check (within 4%).
- Timing points moved: the answer is timed along document.on_sync_reply → main._on_answered →
  history.apply_answer → presenter.show_answer (seven named steps); Push/Pull's "draft visible" moved to
  presenter.draw_prediction (2a); undo's marks to history.undo. Sync probe: timers on export.py's parts,
  frames_and_rows (cached_snapshot, row_of, row_sources), ghosts, ties, level_paths; PROBE_FIX dropped (it's H265).
- Frame: first Push/Pull draft 200 → 11 ms; reload's answer frame 89 → 63 (2 boards built, not 200); Push/Pull's
  answer frame 21 → 37 (bigger answer, more small per-board passes; not felt); undo past the cache 10.9 → 16.5 s
  (FreeCAD's rebuild, not the window).
- Sync, 200 boards: no-change 486 → 133 ms (H262 predicted 55). The gap is per-board work added since: level paths
  17, ties collected twice 16, grain key 15, stock-frame cache hits 14, ghosts 6.
- Friction: queued behind main.gd 25 → 11 → 2; viewport jobs changing main.gd 54% → 31% → 3 of 8; the queue moved to
  document.gd (6 of 7 sharing queued jobs since Phase 1) and presenter.gd (5). Touches misses rose 47% → 61% (63% of
  the 11 since Phase 1).
- Verdict: Phase 1 helped what it aimed at and cost no felt speed. Order of 2a's tools, 3a, 3b unchanged (they chain
  on document.gd/presenter.gd, which Pace does anyway); H459 (3b) shares no listed file with H453–H456, so it could
  run beside them if Pace allows. Suggested additions: a worker-only sync job (cache level_paths, ties once per sync,
  grain after the cache key: ~133 → ~90 ms) and the Touches tool; and a look at undo past the cache.

Changed from the brief: none outside Touches. TEST_YOUR_CODE_FAST not run: no file outside probes/ and docs/ changed.
The 200-board model isn't committed (build_fixture.py makes it; both READMEs say how).

Result: a82632f6; phase-1-measure.md: frame (first draft 200→11 ms, push answer 21→37), sync no-change 486→133 ms (55 predicted; new per-board work), main.gd queueing 25→11→2, queue moved to document.gd/presenter.gd, Touches misses 47→61%; order unchanged; probes/H261-frame-probe, H262-sync-probe, H452-measure-phase-1
