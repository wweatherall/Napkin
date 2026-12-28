# runner: none (a helper the worker tests import, not a test)
"""Configure the FreeCAD test runtime before tests import worker modules explicitly.

freecadcmd does not put a script's folder on sys.path; callers add worker/ first.
Named test_* so this helper stays out of the worker's hash and the app bundle.
"""
import sys

sys.dont_write_bytecode = True


def half_turned_board():
    """The board of William's bundle 2026-12-25 211616: a rectangle turned half way round, so its faces are cones."""
    return [dict(id="r1", type="rect", corner=[0, 0], size=[603.037658691406, 782.087585449219], plane=dict(normal=[0, 0, 1], origin=[0, 0, 0]),
                 x=[0.749030888080597, -0.662535011768341, 0]),
            dict(id="turn", type="revolve", kind="profile", angle=180, body="b", profile=dict(
                drawing=["r1"], normal=[0, 0, 1], areas=[[646.569580078125, 124.182800292969, 0]]),
                axis=dict(point=[1228.89599609375, 187.154907226562, 0], direction=[-0.776623010635376, -0.629965662956238, 0]))]


def ball_on(pole, r, bid="ball"):
    return dict(id="s_" + bid, type="revolve", kind="sphere", center=[pole[0], pole[1], pole[2] + r], normal=[0, 0, 1], diameter=2 * r, body=bid)


def bitten(s, pole, r):
    """What such a ball takes off the half-turned board, worked out with its poles at its sides."""
    import Part
    from FreeCAD import Vector
    return s.model.world_shape(s.model.body("b")).common(
        Part.makeSphere(r, Vector(pole[0], pole[1], pole[2] + r), Vector(1, 0, 0))).Volume


def solids_freecad_shows(s):
    """How many solids FreeCAD shows in the model's saved file: what is visible and isn't a step in a Body (H872)."""
    import shutil
    import FreeCAD as App
    import Part
    s.save()
    copy = s.path + ".looked-at.FCStd"           # opening the model's own path would close the live document
    shutil.copyfile(s.path, copy)
    doc = App.openDocument(copy, True)
    inside = {f.Name for b in doc.Objects if b.TypeId == "PartDesign::Body" for f in b.Group}
    inside |= {o.Name for g in doc.Objects if g.Label == "Component definitions" for o in g.Group}
    solids = sum(len(Part.getShape(o).Solids) for o in doc.Objects
                 if o.Visibility and o.Name not in inside and "Group" not in o.TypeId and o.TypeId != "App::Part")
    App.closeDocument(doc.Name)
    return solids
