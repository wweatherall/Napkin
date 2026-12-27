A bookshelf and its doll's house copy, built in Napkin by simulated mouse and keyboard only (H853, 2026-12-26): what it should have done, what it did, and what to fix.

Built with `../drive/`. No app code changed. Every step sent is in `steps.log`; `check.py` measures a saved model
(`MODEL=<file.FCStd> freecadcmd check.py`). The app is judged against what a woodworker would expect. A workaround
counts as a failure, and so does a refusal that explains itself when the thing should just work.

**The build:** two sides 3/4 x 8 x 30, three shelves 3/4 x 7 1/2 let 1/4" into the sides, a 1/4" back, six #8
countersunk screw holes in each side, 1/4" rounded front edges. 24" wide, then 30", then a copy at one twelfth.

## Result

Everything the brief asked for exists and measures exactly, but Scale did neither half of it as asked. The finished
bookshelf would not stretch, and its copy would not shrink. Each was reached only by taking the bookshelf apart first.

- `bookshelf-24-wide.FCStd`: the bookshelf, every part exact.
- `bookshelf-30-wide.FCStd`: stretched, by going back before the dados and unlinking the sides.
- `bookshelf-and-dolls-house-copy.FCStd`: with the copy at one twelfth, 2 1/2" wide. Its shelves are not copies: I had
  to delete those and draw new ones. `pictures/finished-side-1.jpg` and `finished-side-2.jpg`.
- `bookshelf-and-full-size-copy.FCStd`: kept to show F17, nine shelves where the window shows three.

**Did it feel natural?** Drawing, rounding, mirroring, the row of shelves and the handles did. Joining and scaling did
not: from the first Trim on, most steps needed a second try.

## What would help most, worst first

1. Copying a row must copy its boards, not link each copy to the whole row: the file gets nine shelves for three, and Make
   unique then brings stray ones into the window (F17, F26).
2. A Trim that is refused must take back everything it did, and a board that only touches must not stop it (F05, F05b).
3. Scale a whole piece of furniture, joints and all: move the mirror plane, the row's spacing and every board first, then
   check the Trims (F10, F11, F21; H856 has most of it).
4. Scaling a copy must be able to scale that copy alone (F19).
5. An even scale should scale holes and roundings too, or offer it in the tool (F28).
6. Stretching furniture wider should keep the boards' thickness, or say that it won't (F13).
7. Copying a jointed piece must leave the original's joints live (F18).
8. Cmd+G takes every selected board, and a click on any of them selects the group (F24, F25).
9. Show and accept a hole's distance from two edges, while placing it and in Properties (F01).
10. Cmd+A and Edit > Select All (F08); a box selects every board inside it, linked or not (F22).
11. Make unique works on a whole selection (F23).
12. Trim waits for a yes before it cuts, whatever is selected (F06, F07).
13. Scale understands 1/12 and 1/12x (F20, F27).
14. A guide pressed on an edge takes the edge, and every guide saved is drawn (F02).

## Failures

Each has: tried / expected / happened / did instead. Pictures are in `pictures/`, by the same number.

### The stretch, the reason for this build

**F10. The finished bookshelf won't stretch: the sides are a mirrored pair.** bug
- Tried: box-select everything, Scale, pull the right-hand handle, type 30.
- Expected: a bookshelf 30" wide.
- Happened: the preview drew it (picture 09) and its tip promised "its linked copies scale too". Enter gave "Board 1 and
  Board 2 are linked copies placed apart: scale one and the other follows, or make one unique (U) first" (picture 10).
  That advice doesn't help someone who wants the whole thing wider.
- What blocked it: `op_scale` (worker/scale.py) gives each shared board definition one stretch map. The two sides share
  one definition, and seen from each side the fixed end of the stretch is in a different place, so the two maps differ
  and it refuses. It never considers moving the mirror plane, which is all this needed. H856 (item 2) is on this now.
- Did instead: entered the pair, picked one side, pressed U. That gives up the link between the sides (against G04).

**F11. With the sides unlinked it still won't stretch: the dados.** bug
- Tried: the same stretch again.
- Expected: shelves and sides stretch together, so the joints are never apart.
- Happened: "Board 2 can't change like that: step 9, Trim by Board 5 + 2 more, wouldn't meet the board any more"
  (picture 11). The end of the message, which says what to do, is cut off by the status bar.
- What blocked it: `op_scale` changes one board at a time and checks each board's later steps before the next board has
  moved. The right side goes 6" out while its cutters, the shelves, are still short, so its Trim cuts nothing and is
  refused. The check has to wait until every selected board is scaled. "A trim between two scaled boards" is
  in H856's What can fail; this file is a ready test for it.
- Did instead: undid the unlinking and the Trim, unlinked again, stretched the uncut boards, cut the dados again.

**So: a shelf let into its sides can't be stretched at all today. Two separate faults block it, and fixing F10 alone
only uncovers F11.**

**F13. The stretch made the sides thicker: 3/4" became 15/16".** missing
- Tried: 24" to 30" wide.
- Expected: a wider bookshelf from the same 3/4" boards: longer shelves and back, the right side moved over.
- Happened: everything along the red axis was multiplied by 1.25, so both sides are 15/16" and the dados 5/16" deep.
  Nothing warned of it, and nobody sells 15/16" boards. SketchUp's Scale does the same; a woodworking tool shouldn't.
- Did instead: kept it, to test what the brief asked. Doing it properly means resizing shelves and back and moving a side.

### The doll's house copy

**F19. Scaling the copy would shrink the original too.** missing
- Tried: select the copy, Scale, pull a corner in.
- Expected: a small copy beside the full-size one. That is the point of copying it, and in SketchUp scaling one copy of a
  component scales only that copy.
- Happened: the preview shrank both (picture 19), saying "its linked copies scale too". A copy starts out linked, so
  Scale on it means Scale on everything. There is no "scale only this one".

**F20. "1/12" was taken as an inch size.** confusing
- Tried: type 1/12 with a corner in hand, for a twelfth.
- Expected: a twelfth of the size, or to be asked. No bookshelf is 1/12" across.
- Happened: the box read it as a length and showed ~1/16" (picture 20). The hint offers "2x, 50% or the size", with no fraction.

**F21. And it was refused: the shelves.** bug
- Happened: "Board 10 and Board 11 are linked copies placed apart ... make one unique (U) first" (picture 20). The same
  block as F10, now between the three shelves of a row. An even scale has one answer: shrink the board and the gaps.
- Did instead: tried the advice, which led to F22 and F23.

**F22. A box round the whole copy leaves its back out.** bug
- Expected: everything inside the box is selected.
- Happened: with the box well clear on every side, five of six boards were selected (picture 21). The back is linked to
  the original's back, which is outside the box; that looks like the reason. Scale then worked on a bookshelf with no
  back, and nothing said so.

**F23. Make unique takes one board at a time.** missing
- Tried: select the copy, press U, as the refusal says.
- Happened: "Select a single linked board (or point at one)" (picture 22). Six boards, so six goes, each by
  double-clicking into a pair first.

**F26. Make unique on a copied shelf brought extra shelves with it.** bug, the worst to look at
- Tried: ungrouped and copied again, then unlinked the copy board by board, as F21's message says.
- Expected: that shelf, on its own.
- Happened: the back and the sides unlinked. The top shelf became "its own board", with a second shelf floating 13" above
  the bookshelf (picture 26); in the file it is three shelves. The bottom one is three in the file too. This is F17
  coming out into the window: the copy links to the whole row, so its own copy of the shape is the whole row.
- Did instead: undid it, deleted the copied shelves, and drew three plain ones.

**F27. "1/12x" isn't understood either.** missing
- Happened: "Length: Use a numeric length expression with mm, cm, m, in or ft" (picture 27). 2x works.
- Did instead: worked out 30 / 12 and typed 2 1/2.

**F28. An even scale leaves the roundings and holes full size, so it was refused again.** bug
- Tried: 2 1/2", with every board now unlinked.
- Expected: everything a twelfth, as on a photocopier. Even scaling has no other meaning.
- Happened: "step 2, Fillet 6.35 mm005, wouldn't fit any more (can't round 2 edges at 1/4": the face beside them is only
  ~1/16" across). Make it smaller first ..." (picture 28). It shows an internal name in millimetres, and it is cut off.
- Did instead: turned on `scale_features`, near the bottom of Preferences > View (picture 28b). Neither the hint nor the
  refusal mentions it, and the tab isn't where anyone would look. I found it only by reading the code. A newcomer
  would have stopped here.

**F29. The small bookshelf's round holes are drawn as diamonds** (picture 29). bug, looks only: they are true circles in
the file. The drawing's fineness doesn't follow the size of the part.

**F24. Grouping the bookshelf leaves its sides out.** bug
- Tried: undo the copy, select all six boards, Cmd+G, then copy the group: what a SketchUp user would do first.
- Expected: one group of six boards.
- Happened: "Group of 4 boards". The sides, already a mirrored pair, weren't taken in: the file's group holds the shelf
  row and the back only. Nothing was left selected either.
- Did instead: undid the group.

**F25. In that group, a click on a shelf selects the back.** bug
- Expected: a click on any board of a group selects the group.
- Happened: clicking a shelf, or the back, selected the back alone (picture 25), though the tip under the pointer spoke
  of the 3 shelves. Copy then made a copy of the back and nothing else (picture 24).

### Trim

**F05. A Trim that said "rejected" had cut both sides, and saved them.** bug, breaks G10
- Tried: Trim with the three shelves and the back as cutters, the two sides losing material.
- Expected: the dados cut; the back only touches the sides, so it cuts nothing.
- Happened: "rejected ... Board 7 doesn't overlap any of the other boards, so there is nothing to cut", with the panel
  still open as if nothing had been done (picture 05). In fact both sides had been cut, a step had been added to the
  history, and the file was saved like that; still so after the save settled.
- Why, from the messages and the worker's log: the window sent two actions, one for the row of shelves and one for the
  back. The first was kept when the second was refused.
- Did instead: undid the step I had been told didn't exist, and left the back out.

**F05b. A board that only touches stops the whole Trim.** bug
- Expected: select everything, Trim, and what overlaps is cut. The raised-panel door build met this too (its picture 20).

**F06. Trim ran at once on only the shelves.** bug
- Tried: Trim with three shelves selected (the side had dropped out of the selection because of a driver quirk, below).
- Expected: the panel opens and waits. Three shelves that don't touch have nothing to trim.
- Happened: it chose two shelves as cutters and the third to lose material, ran straight away, and was refused.
- Did instead: Escape and a new selection.

**F07. Trim guessed the cutter from the order I clicked, and cut the shelves.** confusing
- Tried: click a side, Shift-click a shelf, Trim.
- Expected: to be asked, or the sensible guess: shelves are let into sides.
- Happened: applied at once with the sides as the cutter, so the shelves were cut short (picture 07). Swap is offered,
  on a countdown that closes in seconds. With all six boards selected it does wait, so it behaves in two ways.
- Did instead: undid it and clicked the shelves first.

### Placing the holes

**F01. A hole's position can't be seen or typed.** missing
- Tried: drill a hole near where I wanted it, then type its place in Properties.
- Expected: distance from two edges, as every woodworker marks a hole.
- Happened: Properties gives Diameter and Head only (picture 01). The hole had snapped to 4" up but 1.6001" from the
  front, and nothing said so.
- Did instead: undid it and drew five guides, then deleted them.

**F02. Guides I couldn't see, a metre away.** bug
- Tried: drag a guide from the side's back edge and type 2.
- Expected: a line 2" from that edge.
- Happened, three times: the press took a point on the ground behind the edge and saved a guide point over a metre away.
  It was never drawn: the engine reports "Invalid array format for surface" at `guides.gd:262`. The history gained a
  step with nothing to see (picture 02).
- Did instead: read the saved file to find out what had happened, undid, and pressed 2 pixels further into the board.

**F15. The Hole choices open underneath Properties**, so size and depth can't be reached (picture 15). bug
- Did instead: closed Properties.

### Selecting and copying

**F08. Cmd+A selects nothing, and there is no Select All in the Edit menu.** missing
- Tried: Cmd+A, then Scale.
- Expected: everything selected, as in any Mac app (G03).
- Happened: nothing, silently. Scale then sat with no handles, and its hint didn't say it needs a selection (picture 08).
- Did instead: dragged a box round it.

**F14. Copying the whole bookshelf did nothing, the first time.** bug
- Tried: select all, Copy, press on the bottom front corner, right arrow, type 36.
- Expected: a second bookshelf 36" to the right.
- Happened: no copy and no message (picture 14). The corner is rounded, so the press met empty space beside the wood.
- Did instead: pressed on a shelf front. A selection box is on screen; its corner should be something to grab.

**F17. The copied row of shelves is three rows in the FreeCAD file: nine shelves, two of them in the air.** bug, breaks G02
- Expected: the file holds what the window shows (picture 17): three shelves in the copy.
- Happened: each copied shelf is an `App::Link` to the body that holds the whole row, so each brings all three. FreeCAD
  has shelves overlapping at 15 5/8" and 28 5/8", and extra ones at 41 5/8" and 54 5/8", above a 30" bookcase.
  See it: open `bookshelf-and-full-size-copy.FCStd` in FreeCAD, or run `check.py` on it (Boards 10, 11 and 12).

**F18. Copying the bookshelf broke the original's joints.** bug, against G04
- Expected: a copy leaves the original alone.
- Happened: "Board 1's copies share its cut, so it no longer follows Board 5 and 2 more", and the same for Board 2. The
  dados in both bookshelves are now fixed cuts: move a shelf and its dado stays behind. Said in the status bar only,
  after the fact, and cut off at the end.

### Smaller

**F03. Only one of two edges I clicked was rounded.** confusing. The edges of a 3/4" board are close together at a normal
zoom, and the second click missed without a sign (picture 03). Did instead: undid it, zoomed in, checked the list.
After the undo the board was still selected, so Fillet listed all 12 edges and had to be cleared with Escape.

**F04. A typed Z went into Y.** confusing. Undoing the rounding added a faded "Rounded Board 3" row to Properties and
moved every box below it down, so the next value landed in the wrong one (picture 04). Did instead: typed both again.

**F12. A raw internal id is shown as a name.** bug. After U, the breadcrumb and the Trim panel say "Mirrored
b1_0844296e94a3da86a4edf94f8d445d49" (picture 12).

**F16. Properties changes shape once a board has a second step.** confusing. A plain board has a table of sizes and
positions with Pick face... on each row; rounding one edge replaces it with a longer list under other names.

## What worked first time

Fractions typed anywhere. The mirrored copy: a clear preview, exact distance, countersinks facing out. The row of shelves
(13, then 2x). Holes on guide crossings, all six exact. Scale's handles, and holes and roundings that stay round.

## Measured

| | 24" wide | 30" wide | Doll's house, 1/12 of the 30" |
|---|---|---|---|
| Sides | 0.7500 x 8 x 30 | **0.9375** x 8 x 30 | 0.0781 x 0.6667 x 2.5 |
| Shelves (3) | 23 x 7.5 x 0.75 | 28.75 x 7.5 x 0.75 | 2.3958 x 0.6250 x 0.0625 |
| Back | 24 x 0.25 x 30 | 30 x 0.25 x 30 | 2.5 x 0.0208 x 2.5 |
| Screw holes (12) | round, radius 0.0866 | the same | round, radius 0.0072 |
| Countersinks | radius 0.1594, 82° | the same | radius 0.0133, 82° |
| Roundings | round, radius 0.2500 | the same | round, radius 0.0208 |
| Dados (6) | 0.2500 deep | **0.3125** deep | 0.0260 deep |
| Overlaps between boards | none | none | none |

Inches, from the saved files with `check.py`. "Round" means FreeCAD holds a true cylinder.

## The driver's own quirks (not Napkin)

- `key cmd+,` did nothing the one time I sent it; `menu Napkin > Preferences` worked. The driver's README says both do.
  Not looked into: it could be Napkin.
- `click X Y shift` doesn't add to the selection; `keydown shift`, `click`, `keyup shift` does.
