### H452 — Window cleanup: measure Phase 1 (re-run the frame and sync probes, recount the job friction)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: medium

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
