# Where a board's position lives, and what A46 changes (T183, H270)

For William, 2026-11-30. A46 says a board's Placement is where it is. Before building it, this page lists every place
FreeCAD keeps a position on the way from what you drew to the solid you see, the value Napkin writes there today,
and what A46 would make it. Then the trial: the rectangle path converted, and what that broke.

**Answer in three lines.**
- Today a board can carry its position in **9 places** (listed below); Napkin writes into 8 of them (all but the attachment). In
  your `Array example.FCStd` the first board's position is the sum of four (rectangle 1180, hidden definition -1360,
  link -1320, array start -1320), and no object says where its corner is (-140 today).
- A46 keeps **3**: the board's (or copy's) Placement, an array's gap, and a mirror's plane. Everything under a board
  sits at zero, or at its own place on that board when it was drawn on a face.
- The trial (rectangle at zero, board at its corner, the hidden definition at zero, an array's start following its
  first board) left every board where it was, in all ten examples and in your file. **11 checks failed** (arrays 1,
  native 1, scenario 9), plus 3 test files that crashed until their helpers turned boards from where they are. 6
  of the failures are tests that read today's numbers; 5 are one real gap: a row whose first board is deleted or made
  unique. Details and sizes below.

## How the numbers were read

Every value on this page was printed by FreeCAD 1.1.4 (`freecadcmd`), never worked out by hand:

- `probes/H270-placement-inventory/inventory.py` builds each example below through `Session.sync`, the same way the
  app does, and prints every object, every property that moves geometry, and whether FreeCAD's property panel shows
  it. `run.sh [checkout]` reruns it against any checkout (`run.sh scratch/trial` for the trial).
- `dump.py` prints the same for any `.FCStd` (used on a copy of your `Array example.FCStd`; the original was never
  opened).
- `old_file.py` opens a copy of your file with a checkout's worker, adds a board, moves it, makes an array, moves your
  row, saves, reopens, and rebuilds the whole journal from nothing, comparing every board's box each time.

Each example starts the rectangle at (1000, 1000), 300 x 200, pushed 18, and (where there is one) moves it by
(-1180, 0, 0), as in your file, so the board ends with its corner at **(-180, 1000, 0)**.

## The places a position can live

In plain words first, FreeCAD's property name second. "Panel" says whether FreeCAD's property panel shows it.

| # | Where | Property | Panel | What it does |
|---|---|---|---|---|
| 1 | The drawn shape (rectangle, circle, polygon) | `Placement` | shown | where the outline sits inside its board |
| 2 | The drawn shape's attachment | `AttachmentOffset`, `MapMode`, `AttachmentSupport` | hidden | unused by Napkin (always zero / Deactivated) |
| 3 | The pushed solid | Extrusion `Placement` | shown | zero, except after a fit or a stock resize pushes the low end (it shifts here) |
| 4 | The push direction and lengths | Extrusion `Dir`, `LengthFwd`, `LengthRev` | shown | which way and how far; a through-cut's lengths are expressions |
| 5 | The board | `App::Part` `Placement` | shown | today: the moves you made, not where the board is |
| 6 | The hidden definition behind copies | `App::Part` `Placement` | shown | today: the board's moves at the moment it was first copied; ignored by its copies |
| 7 | A copy (link) | `App::Link` `Placement` (= `LinkPlacement`, hidden twin) | shown | the link's moves; the definition's own Placement is ignored (`LinkTransform` false) |
| 8 | An array | `App::Placement` holder `Origin`, `Step`, `Span`, `Count`, and an expression on each copy's Placement | shown | each copy = Origin + Step x n |
| 9 | A mirror | `Part::Mirroring` `Base`, `Normal` (its own `Placement` stays zero) | shown | the mirror plane |

Not positions, but read with them: a fit stores its target plane as `SSTargetPoint` / `SSTargetNormal` and its
corners as `SSFitCorners`, in the target's and the board's own frames (Napkin's properties); a copied hole is a
Draft array with its own intervals; cut and merge runs (`Part::Cut`, `Part::Compound`, `Part::MultiFuse`) and an
assembly (`App::DocumentObjectGroup`, no Placement at all) add nothing.

## One table per way of making a board

"Today" is what Napkin writes now; "A46" is what the ruling makes it (for the rectangle rows, what the trial wrote).

### Rectangle + push/pull

| What | Property | Today | A46 |
|---|---|---|---|
| Rectangle | `Placement` | (1000, 1000, 0) | **(0, 0, 0)** |
| Board | `Placement` | (0, 0, 0) | **(1000, 1000, 0)** |
| Push | Extrusion `Placement` / `Dir` / `LengthFwd` | 0 / (0, 0, 1) / 18 | same |

### Circle (and polygon, the same shape of table)

| What | Property | Today | A46 |
|---|---|---|---|
| Circle sketch (centre) | `Placement` | (1000, 1000, 0) | **(0, 0, 0)** |
| Board | `Placement` | (0, 0, 0) | **(1000, 1000, 0)**, the centre |
| Push | Extrusion | 0 / (0, 0, 1) / 18 | same |

The circle's solid runs from (900, 900); a polygon of radius 100 from (900, 913.4). Their boards would say the centre,
not the box corner (A46: "a circle's or polygon's centre"). Not converted in the trial.

### A board drawn on another board's face, and a cut drawn on a face

Board 1 as above; a 100 x 50 rectangle started at (1050, 1050) on its top face (z 18) and pulled 30 into board 2; a
40 x 40 hole started at (1200, 1100) on the same face, pushed -10.

| What | Property | Today | A46 |
|---|---|---|---|
| Board 2's rectangle | `Placement` | (1050, 1050, 18) | **(0, 0, 0)** |
| Board 2 | `Placement` | (0, 0, 0) | **(1050, 1050, 18)** |
| The hole's rectangle (inside board 1) | `Placement` | (1200, 1100, 18) | **(200, 100, 18)**: its place on board 1 (I80) |
| The hole's push | Extrusion `Dir` / `LengthFwd` | (0, 0, -1) / 10 | same |

### Move by (-1180, 0, 0)

| What | Property | Today | A46 |
|---|---|---|---|
| Rectangle | `Placement` | (1000, 1000, 0) | (0, 0, 0) |
| Board | `Placement` | **(-1180, 0, 0)**: the move | **(-180, 1000, 0)**: where it is |

### Option-copy (a link), copied by (0, 500, 0) after the move

| What | Property | Today | A46 |
|---|---|---|---|
| Rectangle (now inside the hidden definition) | `Placement` | (1000, 1000, 0) | (0, 0, 0) |
| Hidden definition | `Placement` | (-1180, 0, 0), ignored by both links | **(0, 0, 0)** |
| Board 1 (now a link) | `Placement` | (-1180, 0, 0) | **(-180, 1000, 0)** |
| Board 2 (link) | `Placement` | (-1180, 500, 0) | **(-180, 1500, 0)** |

### Array of 3, step (400, 0, 0), after the move

| What | Property | Today | A46 |
|---|---|---|---|
| Hidden definition | `Placement` | (-1180, 0, 0) | (0, 0, 0) |
| Board 1 (link) | `Placement` | (-1180, 0, 0) | (-180, 1000, 0) |
| Array | `Origin` | (-1180, 0, 0), a number of its own | trial: an expression on board 1's Placement; A46 proper: gone |
| Array | `Step` / `Span` / `Count` | (400, 0, 0) / (1200, 0, 0) / 3 | same |
| Boards 2-4 (links) | `Placement` | (-780, 0, 0), (-380, 0, 0), (20, 0, 0) | (220, 1000, 0), (620, 1000, 0), (1020, 1000, 0) |
| | expression | `Array.Origin.x + Array.Step.x * n` | same in the trial; A46 proper: `Board1.Placement.Base.x + Array.Step.x * n` |

### Mirror across x = 0, after the move

| What | Property | Today | A46 |
|---|---|---|---|
| Board 1 | `Placement` | (-1180, 0, 0) | (-180, 1000, 0) |
| Mirrored board | `Part::Mirroring` `Base` / `Normal` | (0, 0, 0) / (1, 0, 0) | same: a mirror's "where" is its plane |
| Mirrored board | `Placement` | (0, 0, 0) | same |

The mirrored board's solid runs from x -120 to 180 in both. A mirror has no Placement of its own to hold a position;
A46's "a copy holds its place" means, for a mirror, its plane. (Worth your yes: the panel will show the plane, not
the mirrored board's corner.)

### Fitted board (board 1, after the move, fitted up to the underside of a top at z 200)

| What | Property | Today | A46 |
|---|---|---|---|
| Board 1 | `Placement` | (-1180, 0, 0) | (-180, 1000, 0) |
| Fit (`Part::Feature` "Fit to plane") | `Placement` | (0, 0, 0) | same |
| Fit target plane | `SSTargetPoint` (target's frame) | (-150, 1000, 200) | **(0, 0, 0)**: the top's own corner |
| Top's rectangle / the top | `Placement` | (-150, 1000, 200) / (0, 0, 0) | (0, 0, 0) / (-150, 1000, 200) |

### Board in an assembly (board 1 and a second board grouped, the group raised 100)

| What | Property | Today | A46 |
|---|---|---|---|
| Assembly | (a plain group: no Placement) | - | same |
| Board 1 | `Placement` | (-1180, 0, 100) | (-180, 1000, 100) |
| Board 8 | `Placement` | (0, 0, 100) | (1000, 1400, 100) |

A Napkin assembly is a plain FreeCAD group, so moving it moves each member's own Placement; with A46 each member then
says where it is. (An App::Part container would hold the assembly's place, but breaks mirrors and links that reach in
or out: worker/CLAUDE.md.)

### Your file, `Array example.FCStd` (read with `dump.py`, on a copy)

| What | Property | In the file | A46 |
|---|---|---|---|
| Base rectangle | `Placement` | (1180, 270, 0) | (0, 0, 0) |
| Rectangle drawn on its face | `Placement` | (1450, 510, 510) | (270, 240, 510) |
| Hidden definition | `Placement` | (-1360, 0, 0), ignored | (0, 0, 0) |
| Board 1 (link) | `Placement` | (-1320, 860, 0) | (-140, 1130, 0) |
| Array | `Origin` / `Step` / `Count` | (-1320, 860, 0) / (1060, 0, 0) / 7 | (start follows Board 1) / (1060, 0, 0) / 7 |
| Boards 17-23 | `Placement` | -260, 800, 1860 ... (expressions) | 920, 1980, 3040 ... |

(The file moved since the page T183 quoted: Board 1's corner is now at (-140, 1130, 0), the solid's box corner.)

## The trial

On the local branch **`claude/h270-placement-trial-trial`** (three commits, ~10 lines, kept apart so each failure
can be pinned on one step):

1. `push.py _new_board_op`: a rectangle's new board is placed at the corner you started at; the rectangle sits at
   zero inside it. Its orientation stays on the rectangle (see "Rotation" below). Circles, polygons, line regions
   and face pulls keep today's layout.
2. `move.py op_make_component`: when a board first becomes a component, its hidden definition goes to zero; only the
   link says where the board is.
3. `move.py new_array`: the array's `Origin` becomes an expression on its first board's Placement, so the array holds
   no number of its own except the gap. (The smallest step towards "holds only the gap"; removing `Origin` outright
   is sized below.)

What it gives, read from FreeCAD (`inventory.py` on the trial): every board in all ten examples has the same world
box as today; the board says (-180, 1000, 0) after the move; links say where they are; holes drawn on a face say
their place on the board, e.g. (200, 100, 18). Your file opens with the trial's worker, takes a new board, a move,
an array of 3 and a move of your row, saves, reopens and rebuilds from its journal to the same boxes (`old_file.py`,
same result as today's worker), so old and new layouts live side by side in one file.

### Tests

Full feature suite (`tools/featuretest.sh`, every worker, tools and viewport feature test), same machine:

| Suite | Today (main b43ecbd) | Trial, steps 1-3 | + step 4 (three test helpers fixed) |
|---|---|---|---|
| worker scenario (all models) | 1161 / 0 | 604 / 9, then stopped (a crash in the fit composite) | 1152 / 9 |
| worker arrays | 18 / 0 | 17 / 1 | 17 / 1 |
| worker native | 87 / 0 | 86 / 1 | 86 / 1 |
| worker plane fit | 22 / 0 | crashed after 8 | 22 / 0 |
| worker properties | 105 / 0 | crashed | 105 / 0 |
| every other suite (34 files: link composite, serve, outside save, floor copy, update old files, cut ties, generations, drawing, all tools and viewport tests) | pass | pass, same counts | pass, same counts |

"Passed / failed" checks, from `tools/featuretest.sh` (the scenario without `--deep`, as the feature suite runs it) (logs kept in the worktree's `scratch/ft_*`). Each step was
also run alone to pin each failure on one step:

| Step | Failures it adds |
|---|---|
| 1. rectangle at zero, board at its corner | 6 checks and 3 crashes, all tests reading today's numbers (below) |
| 2. hidden definition at zero | none |
| 3. array start follows the first board | 5 checks: a real gap in the code (below) |
| 4. (tests only) turn a board from where it is | removes the 3 crashes; 1152 of 1161 scenario checks now run and pass |


### What broke, and why

**Tests that read today's numbers (step 1; the code is right, the test assumed the stacking).**

| Check | File | Why it fails | Fix |
|---|---|---|---|
| rotated rect creates Part::Plane at rotated corners | `test_native.py` (and its scenario twin) | reads the rectangle's own shape, which is now measured from its board | read the board's world shape: 1 line |
| small move 0.2 / 0.396875 / 0.0012 mm: exact translation | `scenario/98_small_distances.py` | expects the board's Placement to equal the move (it now says 18.2: where it is) | compare before and after: 1 line |
| plane refit: indirect expression change updates target fits | `scenario/97_plane_fit_refit.py` | writes `Board.Placement.Base.z = other.Length + 300 mm` and expects the old stacking (rectangle 300 + board 380 = 680); with A46 the board is at 380 | expect 380: 1 line. This is the "expression that reads a placement number" case the updater can't convert (below) |
| (crash) `_rotate_around` turned the panel to 45, 89, 90 ... degrees | `test_plane_fit.py`, `scenario/99_fit_composite.py` | set the board's Placement to a turn about zero, throwing away where the board is, so the fit target landed behind the shelf: "The entire target plane must be ahead of the starting end" | turn from the board's first Placement: 5 lines each, done on the trial branch (step 4) |
| (crash) slice fit has a sloped end | `test_properties.py` | the same, for the rail | 3 lines, done on the trial branch (step 4) |

**A real gap (step 3): a row whose first board goes away.** Five checks, one cause.

| Check | File |
|---|---|
| promoted row: moving survivor moves the row once | `scenario/95_source_promotion.py` |
| delete: nothing it needed is left behind in the file after reopen (I46): `Instance` left | `scenario/96_native_deletion.py` |
| making the original unique promotes the first linked copy and preserves all six positions | `test_arrays.py` (and its scenario twin) |
| assembly row with mirrored members: moving the row moves each side once | `scenario/99_assembly_rows.py` |

Today an array remembers where its first board started (`Origin`), even after that board is deleted or made unique:
a survivor takes over as the row's original and the rest keep their places from the remembered start. With the
array's start following its first board, the start points at a board that's gone (so the deleted board stays in the
file, and moving the survivor doesn't move the row). An assembly of mirrored boards has the same problem the other way:
its mirrors' hidden sources have no Placement of their own, so the start can't follow them and moving the assembly
moves only some members.
I tried the obvious 10-line fix (when a survivor takes over, the start follows the survivor less its place in the
row) and it made things worse: 16 failures, and deleting a row's first board failed to recompute. The patch is kept
beside the trial (`probes/H270-placement-inventory/row_takeover_attempt.patch`) but not on the branch. This needs a small design
first: when the first board of a row goes, does the row's start become the survivor's place (the indices shift), or
does the array keep a start of its own for that case only? The second goes against "an array holds only the gap".

Nothing else broke: cuts (through-cuts and tied floors read bounding boxes, which the trial doesn't change), mirrors,
fits once the test helpers turn boards from where they are, merges, export and `bodies.json`, the journal, undo past 20 steps,
saving and reopening, outside saves, the floor copy, and the updater's own tests all pass with the same counts.
Opening an old file and editing it with the trial worker gives the same boards as today (`old_file.py`).

## Does the window need to change?

No code change. Export sends **world** shapes: `export.py` tessellates `Part.getShape(board)` (the solid where it
really is), cut boxes and grain directions are worked out in world space, and `bodies.json` carries no placement.
In the trial every board's world box matched today's, in every example. One thing the window shows *will* change, for the better:
the Properties panel's Placement column reads the board's `Placement.Base` (`property_panel.gd`). Today that is the
sum of your moves (-1180, 0, 0 for a board that sits at -180); with A46 it is where the board is. A typed position
there then means "put it here", which is what the tooltip ("Position in the parent frame") already promises.

## Can the one-time updater (A43) convert old files?

Yes, for nearly everything, in one of two ways:

- **Rebuild from the journal.** Every op Napkin writes refers to world geometry (corners, face points, vectors), not
  to placements, so replaying an old file's journal with the A46 worker gives the A46 layout with the same boards.
  `old_file.py` checked this on your file: the fresh build equals the file, board for board. That covers every file
  whose model is just its journal.
- **Convert in place** where the file holds what no op says: an undo floor taken from a FreeCAD save
  (`NapkinFloor.FCStd`, A38) or FreeCAD-side edits kept beside the journal (A36). For each board: move the rectangle's
  corner onto the board's Placement and take it off every feature inside (rectangles and sketches by their
  Placement, a `Part::Feature` face or copy by translating its stored shape), set each definition to zero and add its
  old Placement to nothing (links ignore it), rewrite fit corners and target points into the new frames, and turn each
  array's Origin into the follow expression.

What it **can't** convert safely: an expression you (or FreeCAD) wrote that reads a placement value as a number,
such as `Board.Placement.Base.z + 300 mm` or a rectangle's `Placement.Base.x` driving something else. After the
change those numbers mean "where it is" instead of "how far it moved", so the updater should list them and leave
them for you, not guess. Napkin itself writes no such expression today (its through-cut and tied-floor expressions
read bounding boxes, which are unchanged); the one scenario test that writes one is in the list above.

## Rotation: where does a tilted board's turn go?

The trial put only the position on the board and left the orientation on the rectangle, so a rectangle drawn on a
wall still reads `Placement = (0, 0, 0)` with a turn. The other choice is to put the whole pose on the board, so the
rectangle is truly at zero and the board's Placement is both where it is and which way it faces. Grain already
follows a board's rotation (`grain_world`), and fits and frames already compose the full chain, so either works;
the whole-pose choice means the extrusion's direction is always (0, 0, 1) in the board, and a board on a wall shows
its tilt in the panel. Recommended: the whole pose on the board, decided before the circle and polygon paths are
converted, so they are converted once.

## What it would take

Rough sizes for building A46 properly, after the trial:

| Piece | Size |
|---|---|
| Rectangle path (the trial's step 1) and the hidden definition at zero (step 2) | done in the trial: ~10 lines |
| Circles and polygons: board at the centre | small: the same few lines in `_new_board_op` |
| The whole pose on the board (if you choose it) | small: ~10 lines in `_new_board_op`, then check grain defaults and the fit frames |
| Line-drawn regions and new boards pulled from a face (they are stored as shapes, not sketches) | small to medium: move the stored shape to zero; needs your word on where their "start corner" is (the first point drawn?) |
| An array holds only the gap (no `Origin`): copies follow the first board directly | medium: `new_array`, `array_follow`, row and assembly moves, mirrored assembly rows, make unique, delete's take-over, the Properties panel rows; ~60-80 lines once the take-over is decided |
| The 5 test expectations above (step 1) | small: ~10 lines |
| Fits shifting the extrusion's Placement when a low end is pushed or restored (`plane_fit.py` `resize_face`, `_restore`) | decide: keep the shift inside the board (works today, a fourth place a position lives), or move the board and keep the shape at zero; medium if moved |
| The updater (A43): rebuild from the journal, convert in place where there is a floor copy or kept FreeCAD edits, list expressions that read a placement | medium to large: ~150 lines plus tests on the updater's existing fixtures |
| The window | none (it shows world shapes); the Properties panel's position fields start showing where a board is |

## Your call

1. Take A46 forward as above (rectangle, circle, polygon and face-drawn boards; definitions at zero; arrays hold the
   gap)? Recommended.
2. A tilted board: the whole pose on the board (recommended) or position only?
3. A mirror's "where" is its plane, with its own Placement at zero? Recommended: yes, it has nothing else to hold.
4. Old files: rebuild from the journal where the journal is the whole model, convert in place only where there is a
   floor copy or kept FreeCAD edits, and list any expression that reads a placement number? Recommended.
