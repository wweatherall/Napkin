Whether a board's mesh bytes survive a reopen, what the worker pays on an outside reload, and which warm-up removes the first Push/Pull's stall (findings below and in H266's result).

Rerun: set up scratch/frame_probe/ and build source.FCStd as in ../H261-frame-probe/README.md, copy these in, then from
the worktree root run each with freecadcmd (isolated -u/-s). reload_time.py takes WORKER=<worker folder>, so give it a
copy of the old worker for a before.

## Results (2026-11-30, 200 boards, M1, load average 8 to 87)
- Mesh bytes after a reopen, and after a fresh build: 200/200 identical (names from hashCode: 0/200 kept).
- sha1 of all 200 files: 0.5 ms. Writing all 200 (tessellate, edges, pack): 2.1 to 2.8 s.
- reload_outside: 3.57 s before, 3.47 s after (its export 2.14 -> 2.05 s).
- Window, frame taking in a reload: 100/98/89 ms before (200 mesh files read), 63/58/56 ms after (2 read).
- First Push/Pull's first draft / the launch frame, ms, median of three:
  nothing 204-216 / 377; board material 208 / 464; wave face shader 107 / 475; wave edge shader 114 / 451;
  all three 13 / 662; both wave shaders 13 / 563; both wave shaders one a frame after the first draw 13 / 370.
