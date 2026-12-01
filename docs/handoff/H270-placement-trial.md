### H270 — T183: trial: a board's Placement is where it is (A46), and every placement FreeCAD keeps on a board

Author: Claude (integrator) | Date: 2026-11-30 | Status: open | For: large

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
