What `row_trims_kept` costs around an action on a row of 40 boards trimmed across every end, and whether the action leaves the same document; findings below and in H835's Result.

`probes/H835-trimmed-row/run.sh <out folder> [tree]` (outside the sandbox, through `job.py run`; about 15 s) runs each action
in its own FreeCAD, three at a time. `tree` is another checkout to measure (`git archive <commit> | tar -x -C <folder>`).
`CASE` lines carry a hash of every object and board left, so two trees compare with `diff`; the `.rows` files say what differs.
`N=80` makes a longer row.

Before (ec6aee8e) and after H835 read the list of boards once; CPU time, on a busy Mac (load 270):

| Action | lists of boards | time in them |
|---|---|---|
| move another board (80 ms in all) | 41 -> 2 | 9 -> 1-2 ms |
| make a middle copy unique (1.8 s) | 51 -> 11 | 13 -> 4 ms |
| make five unique (4.4 s) | 91 -> 47 | 29 -> 17 ms |
| delete the first (2.0 s) | 41 -> 2 | 9 -> 1 ms |
| detach a middle copy (1.7 s) | 52 -> 12 | 14 -> 4 ms |

Every action left the same document. The plain move is where it shows: about a tenth of the action. The rest of the others' time is FreeCAD's.
FreeCAD's `OutList` comes in a different order from run to run, so the hash sorts it.
