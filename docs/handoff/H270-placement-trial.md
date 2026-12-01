### H270 — T183: trial: a board's Placement is where it is (A46), and every placement FreeCAD keeps on a board

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: large

References: T183; A46 (read it: what William decided); docs/proposals/T183-offsets.md (the tangle, with his example
file `04_Napkin_Drawings/Array example.FCStd`: open a copy only, never the original); I80 (drawings on a face stay on
it); I82, I83 (arrays and copies leaving them); A22c (copies are links); G02 (the file is the model), G14.

Today: a board's position is a sum of offsets nobody reads as one number. In William's file the base rectangle's
Placement says X 1180, the board and its link say -1360, each array copy is a formula, and the first board's corner
is at -180, which no object states. A46 says: the board (or copy) holds its place in the model; the shape under it
sits at zero with its origin at the corner you started drawing at (a circle's or polygon's centre); the hidden
definition is at zero; an array holds only the gap.

Reading path: worker/push.py `op_rect`, `op_push_pull` (how a rectangle becomes a sketch and then a board, and which
objects get a Placement); worker/model.py `_new_board_op`, `new_board`, `new_link`, `definition`; worker/move.py (how a
move, a copy and an array change placements: `App::Placement` holders with `Origin` / `Step` expressions);
worker/mirror.py; worker/plane_fit.py `snapshot` / `source_frame` (fits read positions); worker/assembly.py;
worker/export.py (what the window gets: does it read a world position or the placement chain?).

Touches: docs/proposals/T183-placements.md (new); your trial goes in your worktree's scratch folder. This job's branch carries the report
only: the trial's code changes what FreeCAD files say, which is William's to accept after reading the report.
Keep the trial on a second local branch, `<your branch>-trial`, and name it in your response.

Request:
1. The inventory. For a board made each way Napkin makes them (rectangle + push/pull, circle, polygon, a board drawn
   on another board's face, a move, an Option-copy (link), an array of 3, a mirror, a fitted board, a board in an
   assembly), list every place FreeCAD keeps a position or rotation on the way from the drawn shape to the solid you
   see: each object in the chain (sketch, extrusion or pad, Part, Body or container, Link, Array holder, Mirror,
   Compound, assembly group) and each property on it that moves things (`Placement`, `AttachmentOffset`,
   `MapMode`/`Support`, `LinkPlacement`, `Origin`/`Step` expressions, an extrusion's direction or offset...). For
   each: the value Napkin writes today in a small example (start the rectangle at (1000, 1000), move it by (-1180, 0,
   0) as in William's file), what FreeCAD's own property panel shows the user, and what A46 would make it.
   One table per way of making a board, in plain words first and property names second: William will go through it
   to decide what Napkin shows and what FreeCAD should register.
2. The trial. On the trial branch, make the rectangle path follow A46: the sketch at zero with its origin at the start
   corner, the board's Placement at the start corner, then a move, a copy and an array of 3 on top. Run the worker
   feature tests and the scenario models, and list what breaks (fits, cuts, mirrors, arrays, export, the journal,
   reopening an old file) and why, with a rough size for each fix. Don't fix them all: the list is the result.
3. Say in the report whether the window needs to change at all (if export sends world positions, it may not), and
   whether the one-time updater (A43) can convert old files, with any case it can't.

Checks: the trial's test run (pass/fail per suite) is the evidence; the report's example values should be read from
FreeCAD, not worked out by hand (say which script printed them, kept under scratch/).

Result line: how many placement properties a board can carry today, how many A46 keeps, and what the trial broke.

Response — Claude (opus-coder), 2026-12-01:
Branch claude/h270-placement-trial, commit ee2b684: docs/proposals/T183-placements.md (the inventory, one table per way of making a board, the trial, what broke, the window, the updater, sizes, four questions for William) and probes/H270-placement-inventory/ (inventory.py and run.sh build each example through Session.sync and print every placement property, whether FreeCAD's panel shows it, and each board's world box; dump.py reads any .FCStd; old_file.py opens a copy of `Array example.FCStd`, edits, saves, reopens and rebuilds; today.txt and trial.txt are the outputs). Every value in the report was printed by FreeCAD 1.1.4 through these scripts; the original drawing was only copied, never opened.
Trial branch (local, not for merging): claude/h270-placement-trial-trial, four commits: (1) push.py: a rectangle's board placed at its start corner, the rectangle at zero; (2) move.py: the hidden definition at zero; (3) move.py: an array's Origin is an expression on its first board's Placement; (4) tests only: three helpers turned a board by overwriting its Placement as if it started at zero.
Verified: full feature suite on main b43ecbd all pass (scenario 1161/0); trial steps 1-3: arrays 17/1, native 86/1, scenario 604/9 then stopped, plane fit and properties crashed; with step 4: arrays 17/1, native 86/1, scenario 1152/9, everything else passing with today's counts. Steps 1 and 2 were run alone to pin each failure: step 2 adds none. Every board's world box is identical to today's in all ten examples; the old file edits, saves, reopens and rebuilds from its journal to the same boards with the trial worker. A 10-line fix for the row take-over made it worse (16 failures) and was left off the branch (row_takeover_attempt.patch in the probe).
Changed from the brief: it said the probe scripts go under scratch/; they are in probes/H270-placement-inventory/ (committed), because P96 and probes/README.md say job probes go there so the next job can start from them. The trial itself stayed in a worktree under scratch/ on its own branch, as asked.
Changed from the brief: it asked to keep the trial to the rectangle path, a move, a copy and an array; I also put the hidden definition at zero and made the array's start follow its first board (A46's other two rules), as separate commits, so their breakages are told apart from the rectangle's.
Follow-up: William's four questions at the end of the report (go ahead; a tilted board's whole pose on the board; a mirror's place is its plane; old files rebuilt from the journal, converted in place only with a floor copy or kept FreeCAD edits).
Follow-up: a row whose first board is deleted or made unique needs a design before arrays can hold only the gap (5 failing checks; the report lists the choice).
Follow-up: the scenario was run as the feature suite runs it, not with --deep; the deep run waits for the real build.
For the integrator: the trial branch claude/h270-placement-trial-trial is local only and isn't for merging; keep it until William has read the report.
Result: ee2b684; full feature suite on main and on each trial step; a board can keep its position in 9 places today (Napkin writes into 8), A46 keeps 3 (board or copy Placement, array gap, mirror plane); the trial moved nothing, and it broke 11 checks (6 tests reading today's numbers, 5 from one gap: a row losing its first board) plus 3 test helpers that crashed; the window needs no change; the updater can convert by rebuilding from the journal, except expressions that read placement numbers.
