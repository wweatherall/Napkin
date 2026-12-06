### H306 — Models open in view in FreeCAD

Author: Claude (integrator) | Date: 2026-12-06 | Status: open | For: small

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
