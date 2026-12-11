# H431-journal-size: the journal's size and open time for 500 actions with 3 paths left behind; findings in H431's Result and below

`journal_size.py` builds 500 ops (30 boards, then moves and paints in turn), leaves three 30-op paths behind (at ops
120, 260 and 400: made, then undone) and saves; then it opens the model three times with the tree and three times
with the same journal rewritten as 0.1 without it. `results.json` is the last run.

Run from the worktree:

    python3 tools/job.py run -- /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd \
        -u scratch/fc-user.cfg -s scratch/fc-system.cfg probes/H431-journal-size/journal_size.py

Findings (2026-12-11, FreeCAD 1.1.4, M-series Mac; the worker records the tree, H431's second round): the journal
is 106 KB, of which the tree is 29 KB (90 branch nodes, the path's 500 node IDs, and each step's boards' names);
the .FCStd is 214 KB. Opening takes 205 ms with the tree and 202 ms without it: noise next to FreeCAD loading the
document. `journal_file.record_sync` takes 0.26 ms per sync on that 590-node tree (plain python3, timed apart from
this script). No cap: nothing is dropped, and nothing about the tree crosses the wire with a sync (only `removed`).
(First round, the window sending its tree: 91 KB journal, 14 KB tree without the boards' names.)
