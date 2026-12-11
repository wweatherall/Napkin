# H431-journal-size: the journal's size and open time for 500 actions with 3 paths left behind; findings in H431's Result and below

`journal_size.py` builds 500 ops (30 boards, then moves and paints in turn), leaves three 30-op paths behind (at ops
120, 260 and 400: made, then undone) and saves; then it opens the model three times with the tree and three times
with the same journal rewritten as 0.1 without it. `results.json` is the last run.

Run from the worktree:

    python3 tools/job.py run -- /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd \
        -u scratch/fc-user.cfg -s scratch/fc-system.cfg probes/H431-journal-size/journal_size.py

Findings (2026-12-10, FreeCAD 1.1.4, M-series Mac): the journal is 91 KB, of which the tree is 14 KB (90 branch
nodes plus the path's 500 node IDs); the .FCStd is 214 KB. Opening takes 214 ms with the tree and 211 ms without it:
the difference is noise next to FreeCAD loading the document. No cap: nothing is dropped. A window sends the tree
(without `archived`) with every sync, about the same 14 KB here; a model with thousands of paths left behind would
be the time to send only what changed.
