### H510 — Four bugs from William's evening session: history pictures, Shift-pan, a board vanishing on a fit, a drawing left behind

Author: comitatus-03 (integrator) | Date: 2026-12-12 | Status: open | For: medium

Kind: bug
Brief effort: files_read=4 questions=0 revisions=0 full=false

References: T346; William's feedback bundles in `~/Documents/Napkin/Feedback/` (read each with
`python3 tools/READ_WILLIAMS_FEEDBACK.py "<bundle>" --no-mark`; each has screenshot.png, markup.png where he marked
it, ops.json and the replay); H485 (history pictures moved out of the presenter today); G09, G10, G01.

Reading path: the four bundles below → for each, the file named.

Touches: viewport/history_pictures.gd, viewport/model_history_rail.gd, viewport/camera_rig.gd, viewport/keys.gd, worker/model.py, worker/plane_fit.py, viewport/profiles.gd, worker/push.py

Request: one bug at a time; each reproduced first from the bundle's ops.json, then fixed, with a check that fails
before the fix. If one turns out to be bigger than a fix, stop on that one and say so; do the others.
1. `2026-12-11 230230` "pictures aren't showing here": Model history's Show pictures shows none (he clicked it four
   times). `history_pictures.gd` moved in H485 today: check that first (did the request or its viewport stop being
   wired?).
2. `2026-12-11 230023` "shift and middle click didn't pan for some reason": Shift held, then middle-drag, orbits
   instead of panning, five times (replay). `camera_rig.gd` reads `e.shift_pressed` on the middle press: find what
   loses it (Select's Shift handling, the key path, or the event the mouse sends) — G03, SketchUp pans this way.
3. `2026-12-11 225453` "where did the large flat rectangle go?" and `225530` "when I link the one face to the other
   item the flat rectangle disappears": a large flat board vanishes after Pick face / Apply fit to another board.
   Find whether it's gone in FreeCAD or only not shown; a board must never disappear (G09), and a fit that can't
   work says why (G10).
4. `2026-12-11 225415` "why is there a 2d pie slice left on the ground": the arc-and-lines region the wedge board was
   pulled from stays drawn on the ground after the pull. Find the rule (does a pulled drawing get consumed, as a
   rectangle's does?) and make the region behave the same.

What can fail:
- (3) Save, reopen: every board in the bundle's model is there, before and after the fit.
- (1) Pictures show after an undo and after reopening the model.

Result line: the cause of each, and its check.
