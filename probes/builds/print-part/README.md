A 3D-printer wall hook built in Napkin by mouse and keyboard only (H780, 2026-12-22): the log and what would have made it shorter.

Built with `../drive/`. Every step sent is in `steps.log`; `check.py wall-hook.3mf` checks the export. The first
session took about 11 minutes and 92 requests (lines of `steps.log`).

## Result

`wall-hook.FCStd`, `wall-hook.3mf`, `pictures/finished-side-1.jpg` and `finished-side-2.jpg`. The 3MF is one closed
solid (0 open or doubled edges, 1 piece); FreeCAD calls the body one valid, closed solid.

| | Should be | Is |
|---|---|---|
| Outside size, mm | 30 × 60 × 50 (plate 5 + arm 45) | 30.00 × 60.00 × 50.00 |
| Volume, mm³ | 14376.8 (below) | FreeCAD 14376.8, 3MF 14376.9 |

Plate 30·60·5 = 9000, arm 12·8·45 = 4320, upturn 12·15·8 = 1440. Plate corners R5 −107.3, two #8 countersunk holes
−2 × 110.9 (by hand: these agree with FreeCAD's steps). Fillets as FreeCAD measures them: arm base R4 +161.9, hook
sides R2 −211.5, hook tip R1 −4.5. Holes are at (15, 8) and (15, 52), 4.4 mm with an 8.1 mm, 82° countersink.

## Log

| # | Step | What happened | Mark |
|---|---|---|---|
| 1 | New window | A furniture-sized view; a 30 × 60 part is a speck. 24 wheel notches to get close. No zoom to fit in any menu. | missing |
| 2 | Plate: Rectangle at the origin, `30,60`; Push/Pull `5` | First try. | |
| 3 | Arm position: two Guide lines, 9 and 18 in from the edges; Rectangle from their crossing, `12,8` | "guide crossing" snap, first try. | |
| 4 | Arm: Push/Pull, tap ⌥ (the "joined" badge shows), `35` | First try. | |
| 5 | Upturn: orbit to the far face, Rectangle from the arm's top corner | The corner took the **top** face, not the side I was aiming at; the rectangle was refused, with a good reason. Moving in from the side face's side fixed it. `pictures/stuck-1-wrong-face.jpg` | confusing |
| 6 | Pull the upturn `15` | Joined, first try. | |
| 7 | Screw holes: Hole tool | #8, countersink 82°, through were already set. | |
| 8 | Guide 8 in from the end edge | **On the edge line, or just outside it, the Guide offers a point, not a parallel guide**; only a few pixels inside the face does it offer "Parallel guide". `pictures/stuck-2-guide-point-not-parallel.jpg` | bug |
| 9 | The same guide, from a near top view | **The drag inferred the blue axis, which points at the camera**: the tip read "0 mm on blue axis" and the guide did not land 8 mm in on the plate. Nothing said so. The left arrow (green lock) got round it. `pictures/stuck-3-guide-went-up-the-blue-axis.jpg` | bug |
| 10 | Clear the wrong guides and drill both holes on guide crossings | Edit > Delete Guides takes them all, with no way to delete one, so a good guide had to be drawn again. One earlier guide drag left no guide and no message. The holes were then fine. | missing |
| 11 | Round the plate's corners: Fillet, four edges, `5` | Needed one orbit. The pick list sits over the part. `pictures/note-fillet-list-over-model.jpg` | |
| 12 | Arm base: four edges, `4` | The list reads "Edge of Board 1" four times and **the picked edges are not visibly marked**. `pictures/stuck-4-fillet-list-all-same-name.jpg` | confusing |
| 13 | Hook sides: click both side faces, `2` | Very good: two clicks, ten edges, highlighted. | |
| 14 | Arm 35 → 45: looked for where | Selecting shows nothing to edit. The history rail rolls back but edits nothing. The sliders button (Properties) has a Length per pull. | confusing |
| 15 | Double-click the 35, type | Double-click selects "mm", not the number. ⌘A first. | confusing |
| 16 | Type `45` | **Refused: "FreeCAD couldn't recompute: Fillet 2 mm".** No why, no way forward offered. `pictures/stuck-5-arm-45-refused.jpg` | bug |
| 17 | View step 3 (before the fillets) in Board history, type `45` | Taken, but the board stays at step 2. Putting the steps back: "Step 6 … no longer fits (Invalid edge link: ;#5c1:8;:Hda7,E.Edge46)". `pictures/stuck-6-step-no-longer-fits.jpg` | confusing |
| 18 | The longer arm | **The upturn stayed at its old height**, partway down the arm. Changed its "Z on face" 32 → 42 by hand. `pictures/stuck-7-upturn-left-behind.jpg` | missing |
| 19 | Remove the 2 mm fillet so it can be redone | **A step can't be removed**: right-click gives only "Apply just this step", Properties only a radius. `pictures/stuck-8-no-way-to-remove-a-step.jpg` | missing |
| 20 | Scroll the Properties panel to its end | Further notches zoom the model behind it. `pictures/note-scroll-past-panel-zooms.jpg` | bug |
| 21 | In the history rail, go back to just after the 4 mm fillet; `45`, then `42`; fillet the two side faces again | All taken. The holes survived because they were drilled before the fillets. | |
| 22 | While viewing step 3, the panel's Dimensions read 12 × 8 × 15 | That is the last addition's box, not the board's. `pictures/note-step3-dimensions-12x8x15.jpg` | confusing |
| 23 | Export: File > Export > 3D print | First try. | |
| 24 | Round the sharp cross edges at the hook's tip: click the end face, `2` | A click near the middle of the face first took one smooth edge (`pictures/stuck-9-face-click-took-an-edge.jpg`); a little left took the face. Then **refused: "the face beside them is only 8 mm across"**, though 2 mm a side fits in 8. 1 mm was taken. `pictures/stuck-10-tip-fillet-refused.jpg` | bug |
| 25 | Kill the window, `start` again | The saved model reopens, zoomed far out (row 1). | |

**What followed from changing 35 to 45:** the plate, holes, corner and base fillets followed. The upturn did not move
with the end of the arm, and the fillet on the hook's sides made FreeCAD refuse the change. Without starting again it
took: going back past that fillet, two typed values in Properties, and filleting again.

## What would most shorten the build, worst first

1. What is drawn at the end of a pull stays at that end when the pull's length changes (the upturn follows the arm). — missing
2. A length edit that breaks a later fillet still applies: keep the fillet's edges, or drop that fillet, say which, and offer to redo it. — bug
3. A Board history step can be deleted on its own. — missing
4. Zoom to fit (and to the selection), used when a model opens. — missing
5. The Guide offers a parallel guide when the pointer is on an edge or just off it, not only inside the face. — bug
6. A parallel guide from a face's edge stays in that face unless an arrow locks another axis. — bug
7. Picked fillet edges are highlighted on the part and named by where they are; hovering a list row shows which. — confusing
8. The fillet refusal counts the room correctly (8 mm face, 2 mm a side) and never prints FreeCAD's edge names. — bug
9. Selecting a part shows where to edit its lengths; a click in a length field selects the number. — confusing
10. Properties' Dimensions are the board's at every history step, and scrolling a panel never zooms the model. — bug

What worked first time and should stay: typed sizes, the guide-crossing snap, the "joined" badge, the #8 countersink
preset, clicking a face to fillet all its edges, and the 3MF export.
