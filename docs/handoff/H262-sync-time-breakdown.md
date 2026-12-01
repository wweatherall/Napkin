### H262 — T213: where a sync's time goes on a big model

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: codex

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

Response — Claude (opus-coder), 2026-11-30

Report: docs/proposals/sync-time-breakdown.md. The instrumented real worker and a socket client ran every op type
16 times as do and undo on H261's 200-board model (601 ops, 1,845 objects), load 4.8 to 6.7. Scripts are in
scratch/sync_probe/ and comitatus/04_Personal_Space/opus-coder/Code_Experiments/h262-sync-probe/.

- 95% of the round trip is `Session.export`, and it's paid whatever the op touched: 465 ms of a 486 ms sync that
  changes nothing. The 22 ms in the snapshot probe was `Session.sync` alone; here it's 9 to 64 ms.
- #1, `stock_frame` (`plane_fit.snapshot` → `planar_faces`): 246 ms. Every sync re-reads the faces of the 120 cut
  and mirrored boards (`Shape.Faces`, `Face.Surface`, `normalAt`, `valueAt`). It's the only per-board geometry
  outside `_ENTRY_CACHE`.
- #2, `row` (`Model.arrays_of`): 184 ms. Each of the 200 boards scans all 1,845 objects with `getattr`.
  `doc.findObjects(Type="App::Placement")` does the filter in C++ (0.02 against 1.5 ms per scan), but one index per
  export is the real fix.
- Q18: no. A push on a board with a cut run costs 45 ms in the handler, against 24 ms on a plain board, plus 30 ms
  to re-mesh it. The recompute after the op is 4 ms.
- Both fixes were tried inside the probe worker (no app code): the no-change sync went from 486 to 55 ms, typical
  ops from ~500 to 60–95 ms, and the cut-run push from 573 to 145 ms. Board lists were identical on all 190 syncs.

Changed from the brief: For: was codex; Claude took it from the board (H261 was claimed, Codex out of usage).
The probe folder was created by mistake inside H261's worktree (`scratch/frame_probe/scratch/`) and moved out;
that empty folder is still there (a safety check stopped the rmdir), so H261's owner or William can delete it.

Result: 1e73ce2; quick test passed (tools-only); 95% of a 200-board sync is export: `stock_frame` 246 ms (planar_faces on 120 cut and mirrored boards) and
`row` 184 ms (`arrays_of` scanning 1,845 objects per board); cache `stock_frame` in the board entry and index the
arrays once per export: 486 → 55 ms on a no-change sync, ~500 → 60–95 ms per op, the same board lists.
