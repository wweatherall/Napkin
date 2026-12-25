A child's stacking toy built in Napkin by mouse and keyboard only (H849, 2026-12-25): the log, the bugs with steps to see each, and what would help most.

Built with `../drive/`. No app code changed. `steps.log` has every step sent for the build; the retests afterwards ran in a second, throwaway model.
The whole build and the change of mind were finished, in about a quarter of an hour of the two hours allowed.

## Result

`stacking-toy.FCStd`, `bodies.json` (Napkin's own export), `pictures/finished-side-1.png`, `pictures/finished-side-2.png`.
Measured in FreeCAD with `freecadcmd check.py`; every part is one valid solid, exact to 0.001 mm:

| Part | Wood | Size (mm) | Sits at |
|---|---|---|---|
| Base (Board 1) | Black Walnut | 120 x 120 x 24, all 12 edges rounded 5; hole 16 across, 14 deep, centred | 0, 0, 0 |
| Peg (Board 5) | Hard Maple | 16 across x 114 | in the hole, from Z 10 to 124; touches the base, no overlap |
| Bottom ball (Board 6) | Black Cherry | 60 | on the ground at 170, 60 |
| Middle ball (Board 7) | Yellow Birch | 45, then 52 | sunk 5 into the bottom ball (1060.67 mm3 shared) |
| Head (Board 8) | Basswood | 30 | sunk 4 into the middle ball (457.37 mm3 shared) |

## Log

| # | Step | What happened | Mark |
|---|---|---|---|
| 1 | Rectangle `120,120` at the origin, Push/Pull `24` | First try. | |
| 2 | Fillet, double-click the board, `5` | First try; a chip says "Board 1 (12 edges)" before you commit. | |
| 3 | Circle for the hole | It finds the middle of the top by itself ("centre"). `8`, then a push of `14`: first try. | |
| 4 | Push/Pull the hole's floor up `114` as the peg | The chip says "Pull off a face: Separate piece", so I expected a peg. The tip read "to on edge". It looked right and I went on. | confusing |
| 5 | Sphere, found on the toolbar beside Circle; click the ground, `60` | First try; the hint says all you need. Landed at X ~304.4, Y 50 with grid snap on: only one of the two caught the grid. | confusing |
| 6 | Second ball on top of the first | Nothing snaps to the top of a ball, from the side or from above. Placed by eye: 2 degrees off, tilted. | missing |
| 7 | Straighten it in Properties | Pitch, Roll, Yaw 0, then X, Y, Z: six fields to put one ball on another. | confusing |
| 8 | Head: drawn on open ground, then Move | Move finds no centre, top or bottom on a ball either. Typed X, Y, Z in Properties, working out Z by hand (55 + 45 - 4). | missing |
| 9 | Paint five woods | The base came out maple. **The peg had been part of the base since step 4**, and nothing had said so (`pictures/peg-joined-unasked.png`). | bug |
| 10 | Take the peg's pull out | Board history shows the step, but there is no way to delete it. Pushing the peg back in leaves a 114 pull and a 114 cut in the file. | missing |
| 11 | Right-click that step | Its menu opens in the window's top left corner, over the toolbar (`pictures/step-menu-in-corner.png`). | bug |
| 12 | Click the rail at the left, back to before the peg | Works, and keeps the later steps as a side branch. Properties of Board 1 then lists 11 "Edited Board 2 / 3 / 4" chips that aren't Board 1's. | confusing |
| 13 | Circle on the hole's floor, `8`, pull `114` | A separate peg, tied to the base. It says it follows "Board 1 - top face"; it is the hole's floor. | |
| 14 | Side branch: right-click the bottom ball ("Revolve Board 2"), "Apply just this step to current model" | **Refused with `worker error: OpError: ID collision: b2_990c...`. An amber ball stays on the screen for good, and the rail keeps a step that didn't happen** (`pictures/worst-refused-step-leaves-ball.png`). | bug |
| 15 | Undo | Clears it ("Applied 0 steps"). Closing and reopening does too: the refused step was never saved. | |
| 16 | Three new balls on open ground, places typed, five woods painted | First try, now that I knew how. | |
| 17 | Change of mind: middle ball's Diameter 45 to 52 | It grows up from where it sits and stays sunk 5: right. **The head stays where it was, 11 deep in it** (`pictures/head-swallowed.png`). Z typed again, worked out by hand (55 + 52 - 4). | missing |
| 18 | Zoom to fit (Shift+Z) | With something selected it fits only that, and doesn't say so; the toolbar covers the top of what it fits. | confusing |
| 19 | Export > Drawing and cut list | `no drawing script to write the PDF`: only in a driver window, as H781 found. The parts list is right. | |

The painted balls also show their end grain as a dark patch with a ragged, sawtooth edge (both finished pictures).

## Bugs, with steps to see each

1. **A step applied from a side branch is refused, and leaves a ball behind.** Seen 3 times out of 3; the leftover ball 2 of 3 (not in a
   window that had just been reopened). New model: Rectangle 120,120, pull 24. Circle 8 on top, push 14. Pull the hole's floor up 114. Sphere 60
   on the ground. Click the rail's dot for the push. Rectangle 30,30 on the ground, pull 20. Right-click the ball's dot on the side branch, "Apply just
   this step to current model". The new box and the old ball are both `b2_...`.
2. **Pulling a hole's floor out joins it to the board while the chip says "Separate piece".** 2 of 2. The first four steps above,
   then click the peg: "Rectangular board with a circular recess and a circular addition". A61 has William's words: "any pull,
   like an extrusion, the default should be that it makes a separate one".
3. **A history step's right-click menu opens at the window's top left corner.** 2 of 2. Select a board, open Properties, right-click a green step.

## What would help most, worst first

1. Applying a step from a side branch gives its new boards new IDs, so it can't collide with boards made since; a refusal there clears its draft and its dot on the rail. - bug
2. A ball drawn on another piece is tied to it, as a circle pulled off a face is, so making the lower ball bigger lifts the ones above and keeps how far they're sunk. - missing
3. Sphere and Move snap to a ball's top, bottom and centre, with a tip that says which. - missing
4. Pulling a hole's floor out past the face makes a separate piece (A61), or the chip and tip say "joins Board 1" before you commit. - bug
5. A way to type how far one piece sinks into another (a Depth beside Diameter for a ball sitting on something), instead of working out Z. - missing
6. Delete a step from Board history, later steps kept. - missing
7. A history step's menu opens at the pointer. - bug
8. Properties lists only the selected board's own steps from a side branch. - confusing
9. The rail and its menu say "Sphere" for a ball, not "Revolve Board 2". - confusing
10. Zoom to fit leaves room for the toolbar and the Properties panel, and says "Zoom to selection" when that is what it does. - confusing
11. End grain on a ball fades into the long grain without a sawtooth edge. - confusing
12. Push/Pull's tip says "to edge", not "to on edge". - confusing

## The driver

`../drive/drive.gd` waited up to 90 s, twice, for a wave that would never end (step 14), which looked like a hung window. It now waits 20 s and says
`A WAVE NEVER FINISHED` or `STILL BUSY`, so the next build finds a stuck action by itself.
