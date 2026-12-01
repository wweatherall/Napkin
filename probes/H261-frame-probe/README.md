# H261 frame probe (T212)
Results: Napkin docs/proposals/big-answer-frame-time.md.
To rerun: in a Napkin worktree make scratch/frame_probe/, copy these in; copy viewport/ to scratch/frame_probe/viewport,
apply timing-points.patch to it (patch -p1 from scratch/frame_probe), put frame_probe.gd in viewport/ and frame.gd in
viewport/tests/suites/; symlink worker, materials and shared_facts.json from the repo root; build source.FCStd with
build_fixture.py (freecadcmd; FRAME_REPO, FRAME_H254=the H254 probe.py); then ./all.sh and python3 table.py.
FRAME_ONEPUSH=1 skips the second push; FRAME_STOP=1 quits after the first push (~20 s a run).
The patch is against main as of H266, which warms the wave shaders itself (the FRAME_WARM trial hunk is gone).
