# H262 sync probe (T213)
Where a sync's time goes on the 200-board model, through the real serve loop. Findings: Napkin
docs/proposals/sync-time-breakdown.md (H262); rerun after Phase 1: docs/proposals/phase-1-measure.md (H452).
To rerun: build H261's source.FCStd (../H261-frame-probe/README.md) and copy it here as source200.FCStd (don't commit it);
then from the worktree root `python3 tools/job.py run --limit 2400 -- sh probes/H262-sync-probe/all.sh` (about 3 min)
and `python3 table.py now_a,now_b` here (`now_off` for the timers-off check).
tworker.py wraps the worker's functions by name; when export's parts move, move the timers (H452 did: `cached_snapshot`,
`row_of`/`row_sources`, ghosts, ties, `level_paths`; `world_shape` is a classmethod now). H262's PROBE_FIX patch went
into the app with H265. res_base_*/res_fix_* are H262's client-side files (their worker logs weren't kept);
res_now_* and worker_now_* are H452's.
H464 (three caches): res_before_*/worker_before_* are main at f217921f, res_after_*/worker_after_* the branch, both on a
fresh source200.FCStd; `python3 table.py before_a,before_b` and `after_a,after_b`. The `paths` timer now wraps
`Session.level_paths` (H464's memo), so it counts building `ModelNames` too: about 30 ms on a changing sync, where the
old `ModelNames.paths` timer showed 17 and the constructor went uncounted. `sync ties` is inside `undo+rc`; `grain` is
`grain_world` plus `grain_key`.
