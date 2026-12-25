What a thickness change costs, and whether it leaves the same model, with two workers (H829); and what H823's reading of
every board costs on 160 boards. Findings: brief H829's Response.

- `run.sh <worker folder> <out folder>`: `thickness.py`'s cases side by side, about a minute: `stack` (20 pockets and 3
  dress-ups, the efficiency review's worst case), `both` (a hole, a groove and a rounded edge on both faces), `plain` (the
  same with no dress-ups), `piece` (with a piece on top), `door` (William's five-panel door, every step, then every board).
  Each board is made 4 mm thicker and 2 mm thinner, typed and by pushing either face, and each change undone.
- `compare.py <old.jsonl> <new.jsonl> [-v]`: every property of every object, CPU time, and steps FreeCAD built.
- `bench_h823.py`: 160 boards, 80 tied, a drawing, a Move and a resize; `TAPED=1` with a tape link. `WORKER_DIR` picks the worker.

    git archive <commit> worker | tar -x -C <folder>
    probes/H829-thickness-once/run.sh <folder>/worker scratch/old && probes/H829-thickness-once/run.sh worker scratch/new
