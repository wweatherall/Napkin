A three-legged stool in inches built in Napkin by mouse and keyboard only, using Revolve (H851, 2026-12-26): the log, the failures with pictures, and what would help most.

Built with `../drive/`. No app code changed. Every step sent is in `steps.log`; its numbers are the picture numbers. The splay was a second run
of the window, which counts from 1 again: its pictures start with `s`.
The app is judged here against what it should do, not what it does: a refusal with a clear message, a second try or a
workaround is a finding.

**How far:** finished, in 22 minutes: the dished seat, three turned legs with tenons, the cove made deeper (all three
legs followed), and mortises cut in the seat. `three-legged-stool.FCStd`; `stool-before-change.FCStd` is before the
change of mind.

**Then William:** "tilt the legs ... to make the stool stable". Splayed 10° in the window: the feet went from 4" to 6.6"
out from the middle, the mortises followed, the shoulders sit in the seat and the feet are sawn level.
`stool-splayed.FCStd` is the final stool. It tips over the line between two feet; that line was 2.0" from the middle and
is now 3.3", so it's steadier, but someone sitting on the 6" edge between two legs can still tip it.

![Splayed](pictures/splayed-side-1.png) ![Splayed, from below](pictures/splayed-side-2.png)

Before the splay: ![One side](pictures/finished-side-1.png) ![The other side](pictures/finished-side-2.png)

## Did it feel natural?

In parts. Spinning a finished outline, copying the leg round, lifting the seat and cutting the mortises: yes, close to
one go each. Drawing the outlines, turning the leg upright and finding how to deepen the cove: no. The drawing plane kept
slipping away, a perfect preview was refused twice, the leg stood 45 degrees off without my seeing it, and the cove's
outline took five tries to find (then one drag changed all three legs). Of 37 actions in the finished model, 8 are hides, unhides and deletes of helper lines.

## What would help most, worst first

1. Revolve spins any outline it shows filled and previews, lines and arcs mixed; the turned leg below is the test (14, 15, 16, 17).
2. Double-clicking a face made by a later Revolve opens that Revolve's outline, not the board's first one (24).
3. A picture that says how far a turned board is off upright: Rotate shows its axis at the cursor in words and colour, and a new Rotate starts with no lock (20).
4. Typing an angle in Rotate turns the way the preview is going (19).
5. A drawing plane stays until you change it: Esc ends the line, not the plane, and Line and Arc lock a plane with the arrows before the first click, as Rectangle does (1, 2, 3, 6).
6. Arc snaps to the ends of lines on any plane, or shows plainly that it's on another one (5).
7. Revolve closes an open arc end to end when that makes a groove or a bead, and the preview turns red when the cut would split the board (18).
8. An arc's depth can be typed when editing an outline, and shows while dragging; Properties has a button to each step's outline (25, 27).
9. Revolve offers Cut first when the outline lies inside the board (10), with a steady preview (11).
10. You can see what you draw inside a board (4), and pick and delete one line of a drawing or spin one area of it (7, 8).
11. Editing a copy's outline draws it on the copy you clicked (26).
12. Rotate finds the middle of a round end from any side, and says "centre" only when it's on one (21).
13. Line takes `along,up` (12), and Revolve uses the whole edge you click as the centre line (9).
14. Cmd+A selects everything (28).
15. Zoom to fit keeps clear of the toolbar (22), and no stray line after a dish (23).
16. A part has one name everywhere (29).

From the splay, all useful for any chair, stool or table with leaning legs; the first belongs near the top:

17. Rotate on a row of legs offers "turn every copy" (Q) from a plain click, not only after picking one in Properties (31).
18. Cut legs level with the ground in one step (35).
19. A turned board's Position in Properties is where it stands, not 0" (33).
20. Zoom to fit ignores deleted boards (37).

## Measured after the splay (`measure_splayed.py`, output in `measured-splayed.txt`)

Seat 14.6875" to 15.9375" high. Each leg leans 10.00°, at 0°, 120° and -120° round; its foot is flat at 0.0000", 6.621"
from the middle; the lowest point of its shoulder is 14.7492", above the seat's underside, so no gap. Overlap with the
seat: 0. All parts valid. Not tried: changing the cove again after the splay.

## Measured before the splay (`measure.py`, output in `measured.txt`; `bodies.json` is from here too)

| Part | Asked | Measured |
|---|---|---|
| Seat | 12" across, 1 1/4" thick | 12.0000 x 12.0000 x 1.2500 |
| Dish | 10" across, 3/8" deep | its face runs from 16.125" to 16.5" high: 0.3750 deep |
| Legs | three, 16" long | three solids, 0 to 16.0000" |
| Leg radii | foot 1/2", shaft 7/8", tenon 3/8" | 0.5000, 0.8750, 0.3750 |
| Cove depth | 3/8", then 1/2" | 0.5000 (from the recorded edit: 9.525 mm left of 22.225) |
| Mortises | 3/4" across, 3/4" deep | radius 0.3750, 15.25" to 16.0" |
| Seat and legs overlapping | none | 0.0 cubic inches |

## Findings

| # | What I tried first | What a woodworker expects | What happened | What I did instead | Mark |
|---|---|---|---|---|---|
| 1 | Dish: Line, click the seat's centre, up arrow, move down, `3/8` | A line straight down into the wood | "That axis points straight out of the line's plane". The blue guide line still shows, and typing `3/8` then drew a line across the top instead of down (0011, 0012) | Undid it | bug |
| 2 | Line, left arrow before the first click, to draw on an upright plane | The same as Rectangle, which says "green plane (locked)" (0015) | Nothing: no message, and the line stays on the seat's top (0014) | Tab, clicked the red axis as hinge, typed `90` | missing |
| 3 | Esc to finish a line on the tilted plane, then start the next line | Still on my plane | Esc ended the line and dropped the plane too, so the next line went on the seat's top, and up arrow was refused again (0022) | Undid it, tilted the plane a second time | confusing |
| 4 | Drew the outline where the dish goes | To see what I draw | Everything below the seat's top is hidden inside the wood | Hid the seat, drew, unhid it | missing |
| 5 | Arc from the end of one line to the end of the other | The arc joins them | It looked joined (0030) but was flat on the ground behind them; orbiting showed it (0039). Arc doesn't snap to the ends of single lines on another plane, and gives no sign of it | Undid it and both lines | **bug** |
| 6 | Tab in Arc, to tilt its plane | As in Line and Rectangle | Nothing happens (0040) | Drew a rectangle `5,3/8` on the locked green plane, then the arc corner to corner on it (snaps, green dots) | missing |
| 7 | Revolve on the part of the rectangle above the arc | To spin just that area, as Push/Pull would | It takes the whole drawing, rectangle and arc (0050) | Tried to delete two edges | confusing |
| 8 | Double-click into the drawing, click one edge, Delete | That edge goes | Inside, the arc disappears from view, the click takes the whole rectangle, and Delete removes all of it (0053, 0055) | Kept the lone arc that was left, by luck what I needed | confusing |
| 9 | Revolve the earlier drawing, clicking the short upright line as the centre line | The line is the centre line: the hint says "click an edge ... to use its line" | It only used the point I clicked, and wanted a second point (0036) | Up arrow: refused, as the arc was on the ground (5) | bug |
| 10 | Spin a dish outline that is inside the seat | It cuts, since it's inside the wood | "New board · ⌥ join". Cut isn't mentioned until you tap Option once; it takes two taps (0062, 0064) | Tapped Option twice | confusing |
| 11 | Look at the cut before making it | To see the dish | The preview flickers in patches through the seat's top (0064) | Made it and looked | bug |
| 12 | Leg: Line, typed `9,3/8` for the taper | Along and up, as Rectangle takes `width, height` | "Use a numeric length expression with mm, cm, m, in or ft" (0077) | Drew the taper last, between two ends already there | missing |
| 13 | Started the leg on the red axis with grid snap on, and drew the foot line by eye | The start on a grid mark, the foot line square | It started at 16.872", and the foot line came out 2° off square with nothing to show it | Undid all ten lines; second time, a grid crossing and arrow locks | confusing |
| 14 | Revolve, click in the middle of the filled leg outline | It picks the outline: it's filled, and a filled rectangle can be picked that way (0050) | It isn't picked: the click becomes the first point of a centre line, and a crooked axis appears (0086, 0087) | Esc, then clicked an edge of it | **bug** |
| 15 | Return on a perfect preview of the leg | A leg | "rejected Revolve: the area to spin isn't closed" (0092, 0093) | Undid ten steps and redrew it all | **bug** |
| 16 | The same leg again, on the grid, foot square | A leg | Refused again, same words (0101) | See below | **bug** |
| 17 | Gave up on one outline: undid the arcs, closed the leg with a straight line, spun that (0106, 0107), then bead and cove each as its own Revolve | One outline, one spin | Worked first time, so the arcs in the outline are what sets off the refusal | This is the workaround for 15 and 16. It took 3 Revolves, and hiding the leg, helper lines measured from its foot, and deleting them, to place two arcs | bug |
| 18 | Cove: an arc alone, Revolve, Return on the dashes it offers | It closes end to end and cuts a groove, as it had just closed the bead (0111) | It closes down to the centre line instead (0115), then "the revolve would cut Board 5 into 3 pieces" (0117). The preview showed the cut and no warning | Clicked the arc's two ends myself (0118), tapped Option twice again (it doesn't stay on Cut), Return (0121) | bug |
| 19 | Stand the leg up: Rotate, left lock, centre of its foot, along the leg, move up until the preview stands (it says -90°), type `90` | It goes the way I'm pulling, as lengths do | It turned the other way and went down through the floor (0124, 0125) | Undid it; did it again and clicked instead of typing | bug |
| 20 | Did the same turn again after undo: Q, left lock, the same clicks, clicked at the upright preview | The green axis again, as I pressed the same key | Rotate had kept its green lock from the first turn, so the same key switched it off. It turned 105° about an axis square to the foot's slanting side, centred on the foot's edge. The leg leaned 45° straight away from me and **looked upright** (0127); only the hint's small "axis (face)" said otherwise | Didn't notice for four more steps: slid it under the seat and copied it round, and the copies lay all over (0135). `leg-leans-45.FCStd`. Undid five steps | confusing |
| 21 | Rotate: hover the end of the leg's foot and click when the tip says "centre" | The tip names the point I'm on, as "centre" does in Line (0008) | In Rotate "centre" is only the name of the step. It took the foot's edge, 9.8 and 8 mm off, not its middle (0123, 0137) | Orbited until the foot's end faced me, zoomed in, and waited for the cyan marker (0140) | confusing |
| 22 | Shift+Z with the leg selected | All of the leg in view | Its top is cut off behind the toolbar (0142) | Cleared the selection and fitted again | bug |
| 23 | Looked at the finished stool | A clean dish | A short black line, about an inch long, runs from the dish's centre along the red axis (0147, 0148). Nothing like it is in the model | Left it. It comes and goes with the view, and was back after reopening (finished-side-1, s0001, s0024, s0025) | bug |
| 24 | Change of mind: double-click the cove on the front leg, then on the original leg | The cove's outline opens (the hint says "the drawing that made the face") | The leg's straight body outline opens instead, both times (0152, 0153) | Properties, see 25 | **bug** |
| 25 | Properties > Revolve cut, to make the cove deeper | A depth box, or a button to its outline | "Length" and "Outer radius" are greyed out, "from the outline", with no way to it in sight, and no depth. Clicking that text, double-clicking the step and double-clicking its heading did nothing (0155 to 0158, 0160) | Fifth try: right-click on the step's chip in the history row has "Edit outline" (0159) | missing |
| 26 | Edit outline on the leg I had clicked | The outline on that leg | It's drawn on another leg, and the clicked one turns to clear glass (0152, 0161) | Orbited to the other leg | confusing |
| 27 | Click the round handle at the cove's middle, type `1/2` | 1/2" deep | Nothing at all, and no message (0165, 0166). No depth is shown while dragging either | Dragged by eye; it landed on 1/2" (0167) | missing |
| 28 | Cmd+A to select the whole stool | Everything selected, as in every Mac app | It picked up the Arc tool (0169, 0170) | Dragged a box round it | missing |
| 29 | Trim, to cut the mortises: find the seat in its panel | The names I know | It's "Cylinder" and the legs "Row x3"; Properties calls the legs "Array of 3 Board" and "Board 5" (0154, 0172) | Went by the colours, which are clear | confusing |
| 30 | Trim with all four selected | It cuts the seat: the legs' tenons are inside it | All four go in as cutters and nothing can be cut until one is moved (0172) | Clicked the seat's row, Return (0173, 0174) | confusing |
| 31 | Splay the legs: click a leg, Rotate about its shoulder | Each leg leans outwards | All three lean the same way, as one lump (s0004). The tip says "changes 3 linked boards" but not that there's another way | Found Properties > "Select Board 5", which picks one leg; then Rotate's hint has "Q = turn every copy" (s0011). That did it in one go (s0012, s0013) | confusing |
| 32 | Click "Select Board 5" where it was a few minutes before | The same place | Reopening the file had added rows of grey history chips above it, one of them a turn I had undone (105°), so the button had moved and I hit an empty part (s0006) | Looked again and clicked it | confusing |
| 33 | Read the leg's Position after the splay | X about 4", as before | X, Y and Z all say 0" (s0013), though the leg stands 4" out at the top | Used the picture and measured the file | bug |
| 34 | Tilt a leg that has a square shoulder | A gap or a clash at the seat, shown | The mortise followed, but a 1/8" gap opened under the outside of each shoulder and nothing said so | Lowered the seat 9/16" and the legs 3/8" (s0016, s0018); the seat's cut followed again | missing |
| 35 | Saw the feet level with the floor | A "cut level with the ground" for legs, as every stool needs | There isn't one that I could find | Drew a rectangle on the ground, pulled it down 1", Trim, deleted it. The cut stayed (s0021, s0023, s0024) | missing |
| 36 | Trim, choosing the cutter first | The same each time | This time the first piece I picked was the cutter and it cut at once (s0023); with a box round everything, all four were cutters (30) | None needed | confusing |
| 37 | Shift+Z after deleting the floor board | The stool fills the view | It's framed small, as if the deleted board were still there (s0025) | Left it | bug |

**Did the others follow?** Yes, all three legs, from one drag, and the panel said so before ("Changes here change all 3"),
as did the teal legs while editing (0168). In FreeCAD they are one body with a polar pattern.

What was good: clicking the seat with Revolve took its centre line, found the arc hidden inside it and offered the
missing top line in dashes; Return closed it. Typed lengths with arrow locks drew the leg's straight edges fast, and
Arc takes a typed chord and a typed depth. The dish came out clean (0068).

## The leg outline that is filled but "isn't closed" (15, 16)

To a newcomer: the outline is filled grey, Revolve highlights all of it, the yellow preview is a complete leg, and
then it's gone with a message that contradicts what's on the screen. Nothing shows where the gap is.

Steps, on the ground, top view, inches (x along the leg, y out from its centre line):

1. Line from (18, -1): left lock `1/2`, Esc.
2. Line from (18, -1): right lock `16`, left `3/8`, right (going back) `3/4`, left `1/2`, right (back) `3 3/4`, Esc.
3. Arc from that end: right lock, back, `1 1/2`, then towards the centre line `3/8` (the cove).
4. Line from the cove's end: right lock, back, `1/4`, Esc.
5. Arc from there: right lock, back, `3/4`, then outwards `3/8` (the bead).
6. Line from the bead's end to the end of step 1. The outline fills.
7. Revolve, click an edge of it, click the 16" edge, Return: refused.

`leg-refused-1.FCStd` (first try, from (16.872, 0)) and `leg-refused-2.FCStd` (this one) hold the drawings.

Stored coordinates in mm where lines meet arcs, second try:

| Joint | Line's end | Arc's end | Gap |
|---|---|---|---|
| straight to cove | 749.2999878, -3.1750002 | 749.3, -3.175 | 0.000012 |
| cove to fillet | 711.2000122, -3.1750000 | 711.2, -3.175 | 0.000012 |
| fillet to bead | 704.8500366, -3.1750000 | 704.85, -3.175 | 0.000037 |
| bead to taper | 685.7999878, -3.1750000 | 685.8, -3.175 | 0.000012 |

Lines are stored in single precision, arcs rounded to 0.001 mm. In the first try the worst gap was 0.00028 mm.

Why, as far as I know (code read after the log above; `why_refused.py` run on both files): cutting the plane by the
drawing gives one closed, valid area with 10 edges. `_outline_of` in `worker/revolve.py` then rebuilds its rim from
loose edges (`Part.sortEdges`, `Part.Wire`), and only 3 of the 10 join, so it calls the area open. The area's own
outer wire is closed and makes a valid face, so using that is the likely fix (not tried in the app).

Not explained: three lines and an arc drawn by mouse alone, with a bigger gap (0.00037 mm), spun without trouble
(0103, 0104). So the gap alone isn't the whole cause.

## Driver's own quirks (not the app)

- `menu Tools` picks the first item under Tools (Select). It dropped a revolve under way once.
- The window started by the driver has no drawing script, so File > Export > Drawing and cut list writes `bodies.json` but no
  PDF (0177).
- `pan` orbits, as two fingers do in the app.
