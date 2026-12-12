# T346: Four bugs from William's feedback, 2026-12-11 22:54-23:02, all in ~/Documents/Napkin/Untitled 3.FCStd (app 9be29212). (1) 230230 'pictures aren't showing here': Show pictures in the Model history rail shows none (clicked 4 times) (draft)

Four bugs from William's feedback, 2026-12-11 22:54-23:02, all in ~/Documents/Napkin/Untitled 3.FCStd (app 9be29212). (1) 230230 'pictures aren't showing here': Show pictures in the Model history rail shows none (clicked 4 times); history_pictures.gd moved in H485 today, so check for a regression first. (2) 230023 'shift and middle click didn't pan for some reason': Shift then middle-drag orbits, five tries; camera_rig.gd reads e.shift_pressed on the press. (3) 225453 'where did the large flat rectangle go?' and 225530 'when I link the one face to the other item the flat rectangle disappears': a board vanishes after Pick face / a fit to another board. (4) 225415 'why is there a 2d pie slice left on the ground': the arc-and-lines drawing the wedge board was made from stays on the ground after the pull. Each: reproduce from the bundle's ops.json and replay, fix, and a check that fails before.

## What changes

## Examples

## Checks

