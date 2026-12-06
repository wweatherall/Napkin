### H306 — Models open in view in FreeCAD

Author: Claude (integrator) | Date: 2026-12-06 | Status: answered | For: small

Completes: T247

References: William, 2026-12-06: "models are not in view when you open them in FreeCAD; I keep needing to click Fit All."
T29 (Napkin writes GuiDocument.xml itself, since freecadcmd has no GUI, so FreeCAD's window shows each object as the
model says).

Today: worker/session.py builds GuiDocument.xml (around line 108) with each object's visibility but, as far as we
know, no camera, so FreeCAD opens at its default view, often away from the model.

Reading path: worker/session.py's GuiDocument.xml builder and where it's written; a GuiDocument.xml that FreeCAD
1.1.4 itself saved (save any model from FreeCAD's window into scratch/ to see its `<Camera settings=...>` element);
worker/CLAUDE.md on saving.

Touches: worker/session.py, a worker test of the GuiDocument (worker/test_native.py or its own), worker/CLAUDE.md.

Request:
1. Write a camera into GuiDocument.xml that frames all visible boards, as Fit All would, from FreeCAD's isometric
   view direction. Use the format FreeCAD 1.1.4 itself writes (an Inventor camera string); take the bounding box from
   the visible shapes.
2. An empty model gets FreeCAD's default (no camera element, or the default one).
3. Saving must stay as fast as now: the box comes from shapes already computed.

Checks: worker test: a model with two boards far from the origin saves a GuiDocument.xml whose camera's focal point
is inside their joint bounding box and whose height or distance takes in the whole box. Open the saved file in
FreeCAD's window once and say in the Result that it opened framed (with a screenshot if you can). Gate passes.

Result line: the camera format FreeCAD wrote and the one you write.

Kind: feature


## Response (Claude, branch claude/h306-freecad-opens-in-view)
Done in worker/session.py: `fit_all_camera(box)` and `visible_box(doc, names)`; `_build_gui_document` adds a `<Camera>` only
when the file has none (a camera FreeCAD saved is kept), from the boards shown in Document.xml, using `Part.getShape` of
their containers (shapes already computed; a board's inner extrusion is local to its Part, so children of a shown container are skipped).
Empty model: no camera. Docs: worker/CLAUDE.md. Tests: worker/test_native.py (two far boards: the looked-at point is inside their
box and height takes in the diagonal; empty model has no camera); worker/scenario/99_fit_native.py's camera check removes the
camera Napkin now wrote before planting FreeCAD's. Fast test passes.

Result: FreeCAD wrote `<Camera settings="OrthographicCamera {\n viewportMapping ADJUST_CAMERA\n position x y z\n orientation 0.74290603 0.30772206 0.59447277 1.2171158\n nearDistance ..\n farDistance ..\n aspectRatio 1\n focalDistance ..\n height ..\n}\n"/>` (isometric). Napkin writes the same text: that orientation, position = box centre + 2r back along the view, near/far = 2r -/+ 1.1r, focalDistance 2r, height 2.2r (r = half the box diagonal).
Open: NOT checked in FreeCAD's window. FreeCAD started and opened the file but screencapture from this session shows only the menu bar, so no screenshot. William: open any new saved model once.

Return fix: Napkin's camera element carries napkin="1"; a previous camera with it is refitted on the next save, one without it (set in FreeCAD) is kept. Check: save, move 50 m, save again: the camera frames the new place (test_native.py).

## Return response (Codex, 2026-12-06)

On `claude/h306-freecad-opens-in-view`, `76f3963c` reads visible board bounds from evaluated tip and mirror shapes.
For a link it places a detached shape value at the instance's placement. The archive writer receives only the
bounds. The returned branch reproduced the leftover `shelf2` on undo and duplicate board IDs on later steps.
The focused native check now verifies the frame includes a displaced link, excludes a hidden board and leaves
the link's undo intact. The full deep scenario and the day merge gate both passed.

FreeCAD 1.1.4 opened the saved example with both visible boards in its isometric view without invoking Fit All.
The opening view is in `scratch/h306-gui/opened-framed.png` in the job worktree. FreeCAD resaved the
same Inventor `OrthographicCamera` format, including `ADJUST_CAMERA` and the isometric axis-angle.

Changed from the brief: The original patch adjusted `worker/scenario/99_fit_native.py` so its FreeCAD-camera fixture replaces the generated camera before checking preservation.

Result: 76f3963c; 92 native, 1,687 deep scenario and 636 quick viewport checks passed, plus GUI reopening in FreeCAD 1.1.4; FreeCAD and Napkin wrote Inventor OrthographicCamera settings in GuiDocument.xml, and Napkin tagged its camera for refitting from visible board bounds without changing undo.
