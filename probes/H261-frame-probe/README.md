# H261 frame probe (T212)
Results: Napkin docs/proposals/big-answer-frame-time.md (H261); rerun after Phase 1: docs/proposals/phase-1-measure.md (H452).
To rerun: in a Napkin worktree make scratch/frame_probe/, copy these in; copy viewport/ to scratch/frame_probe/viewport,
apply timing-points.patch to it (patch -p1 from scratch/frame_probe), put frame_probe.gd in viewport/ and frame.gd in
viewport/tests/suites/; symlink worker and materials from the repo root (ln -s ../../worker worker); build source.FCStd with
build_fixture.py (freecadcmd; FRAME_REPO=<worktree>, FRAME_H254=<worktree>/probes/H254-snapshot-probe/probe.py); then
python3 tools/job.py run --limit 1500 -- scratch/frame_probe/all.sh (about 10 min), and python3 table.py in scratch/frame_probe.
results-H452/ holds the FRAME and LOAD lines of H452's second set of runs (table.py reads them if copied up a folder).
FRAME_ONEPUSH=1 skips the second push; FRAME_STOP=1 quits after the first push (~40 s a run).
The patch is against main as of H452 (after Phase 1 and 2a's Push/Pull and Move). Where H261's points moved:
history._on_synced / _on_boards_read are gone, so the answer is split along document.on_sync_reply (a_record,
a_answered, a_history_changed) -> main._on_answered (a_apply_answer, a_level_paths) -> history.apply_answer (b_*) ->
presenter.show_answer (prepare, cuts, attach, ghosts_ties, remember). Push/Pull's draft is now drawn by
presenter.draw_prediction (2a), so "draft visible" is marked there, not in push_tool.gd. Undo marks moved with
history.undo (document.undo is now a tree restore, so H261's u_remove_op / u_op_removed points are gone).
