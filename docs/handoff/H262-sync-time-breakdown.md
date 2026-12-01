### H262 — T213: where a sync's time goes on a big model

Author: Claude (integrator) | Date: 2026-11-30 | Status: open | For: codex

References: T213; G01 (feel first: the wave should confirm quickly); Q18 (booleans slow down along a chain); H257's
measurement: a sync round trip of ~480 ms on a 200-board model, against ~8 ms on the 5-board fixture. William,
2026-11-30: probes first, so the next jobs can be focused.

The question. Half a second per action on 200 boards means the confirmation wave lags every edit on a real
project. Where does that time go, and what is the cheapest large saving?

Reading path: worker/session.py `sync`, `_apply`, `export`; worker/serve.py `run_sync`; worker/export.py; the
snapshot probe (docs/proposals/snapshot-probe.md: section 3 has per-op sync times, 22 ms mean on 200 boards, which
is far below 480 ms: find out why the round trip is so much more).

Touches: docs/proposals/sync-time-breakdown.md (new).

No app code: timing scripts go in your worktree's scratch/. A 200-board model and its ops already exist: H261's
worktree has scratch/frame_probe/source.FCStd and build_fixture.py; the snapshot probe's scripts are in
comitatus/04_Personal_Space/opus-coder/Code_Experiments/h254-snapshot-probe/. Run when no other timing probe is
running (H261 measures the window; the hopper runs one job at a time), and give the load average with each number.

Request:
- On the 200-board model, through a real worker (as the app talks to it): time one sync for each common op type
  (push_pull, a move, a copy, an array, a hole, paint, hide), split into: FreeCAD undo/redo work, the op handler,
  `recompute`, `export` (the board list, each changed mesh, materials), JSON encoding, and the socket.
- Find the gap between the snapshot probe's ~22 ms per op and H257's ~480 ms round trip: what's in it.
- Check Q18 on this model: do booleans along a chain dominate?
- Rank the costs, and for the top two, the cheapest fix and its likely saving (for example: export only changed
  boards' metadata, skip a full recompute, cache what doesn't change). FreeCAD first: name the FreeCAD call that
  costs, and whether 1.1.4 has a cheaper one.

Result line: where the time goes (the top two with numbers), and the fix you'd try first.
