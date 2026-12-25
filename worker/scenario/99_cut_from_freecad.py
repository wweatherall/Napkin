"""H834 (T599): hand-made FreeCAD objects (Cut, Fuse, Body, Link) without Napkin SS* properties must not block actions."""
from contextlib import closing
import os

import FreeCAD as App
import Part

from session import Session

requires = ()
Z = [0, 0, 1]


def _box(bid, x, y, z=0, w=100, d=50, h=20):
    return [
        dict(id=f"r_{bid}", type="rect", plane=dict(normal=Z, origin=[x, y, z]), size=[w, d]),
        dict(id=f"p_{bid}", type="new_board", target=dict(rect=f"r_{bid}"), distance=h, body=bid),
    ]


def _add_hand_made_objects(doc):
    """Add plain FreeCAD Cut, Fuse, Body and Link objects with no Napkin SS* properties."""
    b1 = doc.addObject("Part::Box", "HandBox1")
    b1.Length, b1.Width, b1.Height = 30, 30, 30
    b1.Placement.Base = App.Vector(500, 0, 0)
    b2 = doc.addObject("Part::Box", "HandBox2")
    b2.Length, b2.Width, b2.Height = 10, 10, 40
    b2.Placement.Base = App.Vector(510, 10, -5)
    cut = doc.addObject("Part::Cut", "HandCut")
    cut.Base, cut.Tool = b1, b2

    b3 = doc.addObject("Part::Box", "HandBox3")
    b3.Placement.Base = App.Vector(600, 0, 0)
    b4 = doc.addObject("Part::Box", "HandBox4")
    b4.Placement.Base = App.Vector(605, 0, 0)
    fuse = doc.addObject("Part::Fuse", "HandFuse")
    fuse.Base, fuse.Tool = b3, b4

    body = doc.addObject("PartDesign::Body", "HandBody")
    body.Placement.Base = App.Vector(700, 0, 0)
    sk = body.newObject("Sketcher::SketchObject", "HandSketch")
    for p, q in (((0, 0, 0), (20, 0, 0)), ((20, 0, 0), (20, 20, 0)),
                 ((20, 20, 0), (0, 20, 0)), ((0, 20, 0), (0, 0, 0))):
        sk.addGeometry(Part.LineSegment(App.Vector(*p), App.Vector(*q)))
    pad = body.newObject("PartDesign::Pad", "HandPad")
    pad.Profile = (sk, [""])
    pad.Length = 15

    link = doc.addObject("App::Link", "HandLink")
    link.LinkedObject = body
    link.Placement.Base = App.Vector(750, 0, 0)
    doc.recompute()
    return ("HandCut", "HandFuse", "HandBody", "HandLink")


def _save_with_hand_made(path, base_ops):
    """Build a Napkin file, then save hand-made FreeCAD objects into it as an outside FreeCAD save."""
    with closing(Session(path, fresh=True)) as s:
        s.sync(base_ops)
        s.save()
    doc = App.openDocument(path)
    try:
        names = _add_hand_made_objects(doc)
        doc.save()
    finally:
        App.closeDocument(doc.Name)
    return names


def _vols(s):
    return {bid: round(s.model.world_shape(o).Volume, 2) for bid, o in sorted(s.model.bodies().items())}


def _check_actions_with_freecad_objects(ctx):
    path = os.path.join(ctx.TESTDIR, "cut-from-freecad.FCStd")
    base = _box("a", 0, 0) + _box("b", 120, 0) + _box("c", 60, 10, 0, 80, 30, 20) + _box("d", 300, 0)
    hand_names = _save_with_hand_made(path, base)

    with closing(Session(path)) as s:
        before_vols = _vols(s)
        ctx.check("reopened model keeps hand-made FreeCAD Cut, Fuse, Body and Link",
                  all(s.doc.getObject(n) is not None for n in hand_names),
                  [n for n in hand_names if s.doc.getObject(n) is None])

        # Exercise one of each kind of Napkin action (both row_trims_kept callers and IN_PLACE actions).
        actions = [
            dict(id="r1", type="rect", plane=dict(on=dict(body="a", normal=Z, point=[10, 10, 20])), size=[10, 10]),
            dict(id="ci1", type="circle", plane=dict(on=dict(body="a", normal=Z, point=[30, 25, 20])), radius=5),
            dict(id="pg1", type="polygon", plane=dict(on=dict(body="a", normal=Z, point=[50, 25, 20])), radius=5, sides=6),
            dict(id="ln1", type="line", plane=dict(on=dict(body="a", normal=Z, point=[60, 10, 20])), end=[70, 10, 20]),
            dict(id="ar1", type="arc", plane=dict(on=dict(body="a", normal=Z, point=[60, 20, 20])), mid=[65, 23, 20], end=[70, 20, 20]),
            dict(id="cv1", type="curve", plane=dict(on=dict(body="a", normal=Z, point=[60, 30, 20])),
                 poles=[[60, 30, 20], [63, 35, 20], [67, 35, 20], [70, 30, 20]]),
            dict(id="gd1", type="guide", point=[0, 0, 0], direction=[1, 0, 0]),
            dict(id="pp1", type="push_pull", target=dict(rect="r1"), distance=-5),
            dict(id="rs1", type="resize_stock", target=dict(face=dict(body="b", normal=[1, 0, 0], point=[220, 25, 10])), distance=10),
            dict(id="fl1", type="fillet", targets=[dict(body="b", a=[120, 0, 20], b=[230, 0, 20])], radius=2),
            dict(id="ch1", type="chamfer", targets=[dict(body="b", a=[120, 50, 20], b=[230, 50, 20])], size=2),
            dict(id="hl1", type="hole", face=dict(body="a", normal=Z, point=[80, 25, 20]), center=[80, 25, 20], diameter=6),
            dict(id="mv1", type="move", targets=["a"], vector=[0, 5, 0]),
            dict(id="rt1", type="rotate", targets=["b"], centre=[120, 0, 0], axis=Z, angle=10),
            dict(id="mr1", type="mirror", targets=["a"], new_ids=["a_m"], group="mg1",
                 plane=dict(point=[0, 100, 0], normal=[0, 1, 0])),
            dict(id="ga1", type="make_assembly", targets=["b", "c"], new_id="asm1"),
            dict(id="ug1", type="ungroup", targets=["b"]),
            dict(id="tr1", type="solid", kind="trim", targets=["c", "a"], cutters=1),
            dict(id="rc1", type="move", targets=["d"], vector=[0, 100, 0], copy=True, count=2, new_ids=["d2", "d3"]),
            dict(id="an1", type="array_number", body="d", row="rc1", number=4, new_ids=["d4"]),
            dict(id="as1", type="array_spacing", body="d", row="rc1", vector=[0, 110, 0]),
            dict(id="dt1", type="detach", targets=["d2"]),
            dict(id="mu1", type="make_unique", targets=["d3"]),
            dict(id="hd1", type="hide", targets=["d4"], hidden=True),
            dict(id="rn1", type="rename", kind="board", object_id="d4", label="Renamed"),
            dict(id="sm1", type="set_material", targets=["a"], material="white-oak"),
            dict(id="tg1", type="turn_grain", targets=["a"]),
            dict(id="ft1", type="fit", body="d2", target_body="a", axis=1, fit_mode=1, reverse=True,
                 face=dict(normal=[0, 1, 0], point=[50, 55, 10])),
            dict(id="ut1", type="untie", body="d2"),
            dict(id="dg1", type="delete_guides"),
            dict(id="dl1", type="delete", targets=["d4"]),
            dict(id="su1", type="solid", kind="union", targets=["a", "c"]),
        ]
        with ctx.affects("a", "b", "c", "d", "a_m", "d2", "d3", "d4"):
            s.sync(base + actions)
        bad = [(r["id"], r["type"], r.get("message")) for r in s.status() if r["status"] != "ok"]
        ctx.check("every kind of Napkin action succeeds with hand-made FreeCAD Cut, Fuse, Body and Link present",
                  not bad, bad)
        ctx.check("hand-made FreeCAD objects stay untouched",
                  all(s.doc.getObject(n) is not None for n in hand_names), hand_names)

        # Undo all Napkin actions back to the FreeCAD-saved floor.
        with ctx.affects("a", "b", "c", "d", "a_m", "d2", "d3", "d4"):
            s.sync(base)
        ctx.check("undo back to floor restores boards and keeps hand-made FreeCAD objects",
                  _vols(s) == before_vols and all(s.doc.getObject(n) is not None for n in hand_names),
                  (_vols(s), before_vols))


def _check_trimmed_row_still_keeps_trim_with_freecad_cut(ctx):
    """What can fail: row_trims_kept must still carry a row's trim onto a leaving copy when a hand-made Cut is present."""
    path = os.path.join(ctx.TESTDIR, "cut-from-freecad-trimmed-row.FCStd")
    rails = ["r0", "r1", "r2"]
    base = (
        _box("r0", 40, 60, 10, 200, 40, 20)
        + [dict(id="row", type="move", targets=["r0"], vector=[0, 180, 0], copy=True, count=2, new_ids=rails[1:])]
        + _box("stile", 0, 0, 0, 60, 1000, 14)
        + [dict(id="trim", type="solid", kind="trim", targets=["stile", *rails], follow=True)]
    )
    _save_with_hand_made(path, base)

    with closing(Session(path)) as s:
        trimmed = _vols(s)
        want = 200 * 40 * 20 - 20 * 40 * 4
        ctx.check("trimmed row with hand-made Cut has expected volume", trimmed["r1"] == want, trimmed)

        for kind, oid in (("make_unique", "mu"), ("detach", "dt")):
            with ctx.affects(*rails):
                s.sync(base + [dict(id=oid, type=kind, targets=["r1"])])
            bad = [r.get("message") for r in s.status() if r["status"] != "ok"]
            after = _vols(s)
            ctx.check(f"{kind} on trimmed row with hand-made Cut keeps its trim",
                      not bad and after == trimmed, (bad, after, trimmed))
            with ctx.affects(*rails):
                s.sync(base)
            ctx.check(f"undo of {kind} restores trimmed row", _vols(s) == trimmed, (_vols(s), trimmed))


def run(ctx):
    _check_actions_with_freecad_objects(ctx)
    _check_trimmed_row_still_keeps_trim_with_freecad_cut(ctx)
