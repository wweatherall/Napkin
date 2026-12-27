"""Scenario: Edit the outline again (T615, H864): which drawing made a face; a turned leg with a bead, a cove and a hole
taken a fatter bead, a longer foot and a bored middle; three linked legs; refusals; pulled boards, mortises and tenons;
every face of a row, a mirrored and a turned leg opens its own drawing (H875)."""
import copy
import math
import os
import tempfile

import FreeCAD as App
import Part
import Sketcher

from common import V, mesh_sag
from curve import bspline
from edit_drawing import drawing_at
from session import Session

requires = ()
FRONT = [0, -1, 0]
Z = [0, 0, 1]


def line(oid, a, b, on=None):
    return dict(id=oid, type="line", plane=dict(origin=[a[0], 0, a[1]], normal=FRONT), end=[b[0], 0, b[1]])


def leg_ops(bid="leg"):
    """Half a leg in the x-z plane: a shank 20 mm in radius, a bead at 60 standing 5 mm proud, 120 mm tall."""
    return [line("l1", (0, 0), (20, 0)), line("l2", (20, 0), (20, 50)),
            dict(id="a1", type="arc", plane=dict(origin=[20, 0, 50], normal=FRONT), mid=[25, 0, 60], end=[20, 0, 70]),
            line("l3", (20, 70), (20, 120)), line("l4", (20, 120), (0, 120)),
            dict(id="rv1", type="revolve", kind="profile", body=bid, axis=dict(point=[0, 0, 0], direction=Z),
                 profile=dict(drawing=["l1", "l2", "a1", "l3", "l4"], normal=FRONT, areas=[[10, 0, 30]]))]


COVE = [dict(id="c1", type="circle", plane=dict(normal=FRONT, origin=[20, 0, 100]), radius=4),
        dict(id="rv2", type="revolve", kind="profile", cut=True, into="leg", axis=dict(point=[0, 0, 0], direction=Z),
             profile=dict(drawing=["c1"], normal=FRONT, areas=[[20, 0, 100]]))]
HOLE = [dict(id="h1", type="hole", face=dict(body="leg", normal=[0, 0, 1], point=[8, 0, 120]), center=[8, 0, 120],
             diameter=6, depth_type="blind", depth=15)]


def run(ctx):
    check = ctx.check
    tmp = tempfile.mkdtemp(prefix="napkin-edit-drawing-")

    def model(name, ops):
        s = Session(os.path.join(tmp, name + ".FCStd"), fresh=True)
        s.sync(ops)
        bad = [a for a in s.applied if a.get("status") != "ok"]
        check(f"{name}: the model is made", not bad, bad)
        return s

    def opened(s, bid, point=None, normal=None, name=""):
        return drawing_at(s.model, bid, dict(body=bid, point=point, normal=normal) if point else None, name)

    def edit(d, bid, change=None, axis=None, oid="ed1"):
        geometry = copy.deepcopy(d["geometry"])
        if change:
            geometry = change(geometry) or geometry
        op = dict(id=oid, type="edit_drawing", body=bid, object=d["object"], plane=d["plane"], geometry=geometry)
        if axis is not None:
            op["axis"] = axis
        return op

    def tried(s, ops, op):
        s.sync(ops + [op])
        last = s.applied[-1]
        return dict(status=last.get("status"), error=last.get("message", ""))

    def vol(s, bid):
        return s.model.world_shape(s.model.body(bid)).Volume

    def at(d, uv):
        return V(*d["origin"]) + V(*d["x"]) * uv[0] + V(*d["y"]) * uv[1]

    # ---------- which drawing ----------
    leg = leg_ops() + COVE + HOLE
    s = model("leg", leg)
    side = opened(s, "leg", [20, 0, 30], [1, 0, 0])
    d = side["drawing"]
    check("the leg's side opens its own outline", d and len(d["geometry"]) == 6 and d["spin"]["angle"] == 360, side)
    check("the outline's points are where the leg is", d and all(
        abs(at(d, p).y) < 1e-6 and -1e-6 <= at(d, p).z <= 120 + 1e-6 for g in d["geometry"] for p in (g["a"], g["b"])), d)
    check("u is along the centre line", d and abs(abs(V(*d["x"]).z) - 1) < 1e-9, d)
    round_way = opened(s, "leg", [0, 20, 30], [0, 1, 0])["drawing"]
    check("so does its far side", round_way and round_way["object"] == d["object"], round_way)
    cove = opened(s, "leg", [16, 0, 100], [1, 0, 0])["drawing"]
    check("the cove opens its circle", cove and [g["kind"] for g in cove["geometry"]] == ["circle"] and cove["cut"], cove)
    hole = opened(s, "leg", [11, 0, 115], [-1, 0, 0])
    check("a hole answers its step, not a drawing", hole["drawing"] is None and hole["step"]["kind"] == "sized", hole)
    check("with no face, the board's first step", drawing_at(s.model, "leg")["drawing"] == d)
    import export
    axle = export.centre_line_of(s.model, s.model.body("leg"))
    check("the leg has its centre line, a little past both ends", axle["object"] == d["object"] and abs(axle["a"][0]) < 1e-6
          and abs(axle["a"][2] - axle["b"][2]) > 124, axle)
    named = opened(s, "leg", name=d["object"])["drawing"]
    check("a step opens by its name", named == d, named)

    # ---------- the bead bigger, the cove and the hole stay ----------
    before = vol(s, "leg")
    up = V(*d["y"])
    out = 1 if up.x > 0 else -1

    def fatter(geometry):
        for g in geometry:
            if g["kind"] == "arc":
                g["mid"] = [g["mid"][0], g["mid"][1] + 5 * out]
    entry = tried(s, leg, edit(d, "leg", fatter))
    check("the bead gets bigger", entry["status"] == "ok" and vol(s, "leg") > before + 1000, (entry, vol(s, "leg"), before))
    shape = s.model.world_shape(s.model.body("leg"))
    check("the bead stands 10 mm proud", shape.isInside(V(29.9, 0, 60), 1e-3, True) and not shape.isInside(V(30.1, 0, 60), 1e-3, True))
    check("the cove and the hole are still there", not shape.isInside(V(18, 0, 100), 1e-3, True)
          and not shape.isInside(V(8, 0, 110), 1e-3, True) and shape.isInside(V(14, 0, 100), 1e-3, True))
    fat = vol(s, "leg")
    s.sync(leg)
    check("undo takes one change back", abs(vol(s, "leg") - before) < 1e-3, (vol(s, "leg"), before))

    # ---------- a thicker, longer shank: the cove follows the side, the hole follows the end ----------
    def top_side(geometry, dr=0.0, du=0.0):
        flip = V(*d["x"]).z
        for g in geometry:
            for k in ("a", "b", "mid"):
                if k not in g:
                    continue
                p = at(d, g[k])
                if p.z > 70 - 1e-6 and p.x > 19 and not (g["kind"] == "arc"):
                    g[k] = [g[k][0], g[k][1] + dr * out]
                if p.z > 120 - 1e-6:
                    g[k] = [g[k][0] + du * flip, g[k][1]]

    def thicker(geometry):
        top_side(geometry, 3.0, 10.0)
        joint = next(g for g in geometry if g["kind"] == "arc")       # the bead's upper end goes with the side it meets
        for k in ("a", "b"):
            if at(d, joint[k]).z > 69:
                joint[k] = [joint[k][0], joint[k][1] + 3.0 * out]
    entry = tried(s, leg, edit(d, "leg", thicker))
    shape = s.model.world_shape(s.model.body("leg"))
    check("a thicker upper shank, 10 mm longer", entry["status"] == "ok" and abs(shape.BoundBox.ZMax - 130) < 1e-6
          and shape.isInside(V(22.5, 0, 85), 1e-3, True), (entry, shape.BoundBox))
    check("the cove went out with the side", not shape.isInside(V(21, 0, 100), 1e-3, True)
          and shape.isInside(V(18, 0, 100), 1e-3, True))
    check("the hole went up with the end, as deep as it was", not shape.isInside(V(8, 0, 129), 1e-3, True)
          and shape.isInside(V(8, 0, 111), 1e-3, True) and shape.isInside(V(8, 0, 112), 1e-3, True))
    check("nothing is shut up inside the wood", all(len(x.Shells) == 1 for x in shape.Solids))

    # ---------- the centre line: a pipe ----------
    s.sync(leg)
    entry = tried(s, leg, edit(d, "leg", axis=-10.0 * out))
    shape = s.model.world_shape(s.model.body("leg"))
    check("the centre line moved 10 mm out makes a pipe", entry["status"] == "ok"
          and shape.isInside(V(-39, 0, 30), 1e-3, True) and not shape.isInside(V(-41, 0, 30), 1e-3, True) and not shape.isInside(V(-10, 0, 30), 1e-3, True), (entry, shape.BoundBox))
    check("the cove went round the new centre line", not shape.isInside(V(-38, 0, 100), 1e-3, True)
          and shape.isInside(V(-34, 0, 100), 1e-3, True))
    entry = tried(s, leg, edit(d, "leg", axis=8.0 * out))
    check("across the outline is refused in words", entry["status"] != "ok" and "centre line" in entry.get("error", ""), entry)

    # ---------- refusals leave nothing ----------
    def crossed(geometry):
        foot = [g for g in geometry if g["kind"] == "line"]
        for g in foot:
            for k in ("a", "b"):
                p = at(d, g[k])
                if abs(p.z) < 1e-6 and p.x > 19:
                    g[k] = [g[k][0] + 125 * V(*d["x"]).z, g[k][1] - 5 * out]
    entry = tried(s, leg, edit(d, "leg", crossed))
    check("an outline over itself is refused", entry["status"] != "ok" and "cross" in entry.get("error", ""), entry)
    entry = tried(s, leg, edit(d, "leg", lambda g: g[1:]))
    check("an open one too", entry["status"] != "ok" and "closed" in entry.get("error", ""), entry)
    check("and the leg is as it was", abs(vol(s, "leg") - before) < 1e-3, vol(s, "leg"))

    def no_top(geometry):                   # the upper shank's side taken out: a cone from the bead to the end's middle
        ring = [g for g in geometry if any(at(d, g[k]).z > 119 and at(d, g[k]).x > 19 for k in ("a", "b"))]
        end = next(g for g in ring if all(at(d, g[k]).z > 119 for k in ("a", "b")))
        shank = next(g for g in ring if g is not end)
        low = next(k for k in ("a", "b") if at(d, shank[k]).z < 119)
        middle = next(k for k in ("a", "b") if at(d, end[k]).x < 1)
        return [g for g in geometry if g not in ring] + [dict(kind="line", a=shank[low], b=end[middle])]
    entry = tried(s, leg, edit(d, "leg", no_top))
    check("a cove with no side left is named, and the change isn't taken", entry["status"] != "ok"
          and "Revolve cut" in entry.get("error", ""), entry)

    # ---------- a point put on a side, and taken off ----------
    def pinched(geometry):
        low = next(g for g in geometry if g["kind"] == "line" and all(at(d, g[k]).x > 19 and at(d, g[k]).z < 51 for k in ("a", "b")))
        mid = [(low["a"][0] + low["b"][0]) / 2, (low["a"][1] + low["b"][1]) / 2 - 4 * out]
        new = dict(kind="line", a=mid, b=low["b"], of=low["was"])
        low["b"] = mid
        geometry.append(new)
    waist = tried(s, leg, edit(d, "leg", pinched))
    again = opened(s, "leg", name=d["object"])["drawing"]
    check("a point on a side makes a waist", waist["status"] == "ok" and len(again["geometry"]) == 7 and vol(s, "leg") < before, waist)

    # ---------- saved, reopened, and replayed ----------
    ops = leg + [edit(d, "leg", fatter)]
    s.sync(ops)
    s.save(os.path.join(tmp, "out"))
    path = os.path.join(tmp, "leg.FCStd")
    later = Session(path)
    check("saved and reopened it is the same leg", abs(vol(later, "leg") - fat) < 1e-3, (vol(later, "leg"), fat))
    check("and its outline still opens", len(opened(later, "leg", name=d["object"])["drawing"]["geometry"]) == 6)

    # ---------- three linked legs ----------
    three = leg_ops() + [dict(id="mv1", type="move", targets=["leg"], vector=[100, 0, 0], copy=True, count=1, new_ids=["leg2"]),
                         dict(id="mv2", type="move", targets=["leg"], vector=[0, 100, 0], copy=True, count=1, new_ids=["leg3"])]
    s = model("three", three)
    d2 = opened(s, "leg2", [120, 0, 30], [1, 0, 0])["drawing"]
    check("a linked copy opens the outline where it stands", d2 and abs(at(d2, d2["geometry"][0]["a"]).x - 100) < 25, d2)
    with ctx.affects("leg", "leg2", "leg3"):
        entry = tried(s, three, edit(d2, "leg2", fatter))
    sizes = [round(vol(s, b), 3) for b in ("leg", "leg2", "leg3")]
    check("all three take the new bead", entry["status"] == "ok" and len(set(sizes)) == 1 and sizes[0] > 150000, (entry, sizes))
    mirrored = leg_ops() + [dict(id="mi1", type="mirror", targets=["leg"], new_ids=["legm"], group="gm",
                                 plane=dict(point=[60, 0, 0], normal=[1, 0, 0]))]
    s = model("mirrored", mirrored)
    dm = opened(s, "legm", [100, 0, 30], [-1, 0, 0])["drawing"]
    check("a mirrored copy opens it on its own side", dm and abs(at(dm, dm["geometry"][0]["a"]).x - 120) < 25, dm)
    with ctx.affects("leg", "legm"):
        entry = tried(s, mirrored, edit(dm, "legm", fatter))
    check("and both sides change", entry["status"] == "ok" and abs(vol(s, "leg") - vol(s, "legm")) < 1e-3, entry)

    # ---------- a pulled board: its own outline, a mortise, a rounding, a tenon ----------
    board = [dict(id="r1", type="rect", plane=dict(origin=[0, 0, 0], normal=Z), size=[200, 80]),
             dict(id="n1", type="new_board", target=dict(rect="r1"), distance=20, body="b"),
             dict(id="r2", type="rect", plane=dict(on=dict(body="b", normal=Z, point=[40, 20, 20])),
                  size=[30, 10]),
             dict(id="p2", type="push_pull", target=dict(rect="r2"), distance=-8),
             dict(id="f1", type="fillet", radius=6, targets=[dict(body="b", a=[200, 80, 2], b=[200, 80, 18])])]
    s = model("board", board)
    own = opened(s, "b", [100, 0, 10], [0, -1, 0])["drawing"]
    check("a board's side opens its rectangle", own and len(own["geometry"]) == 4 and not own["cut"]
          and abs(own["pull"][1] - own["pull"][0] - 20) < 1e-6, own)
    wall = opened(s, "b", [55, 20, 15], [0, 1, 0])["drawing"]
    floor = opened(s, "b", [55, 25, 12], Z)["drawing"]
    check("a mortise's wall and floor open the mortise's", wall and floor and wall["object"] == floor["object"] and wall["cut"], wall)
    top = opened(s, "b", [150, 40, 20], Z)["drawing"]
    check("the top opens the board's own", top and top["object"] == own["object"], top)
    rounding = opened(s, "b", [200 - 6 + 6 * math.sqrt(0.5), 80 - 6 + 6 * math.sqrt(0.5), 10], [math.sqrt(0.5)] * 2 + [0])
    check("a rounding answers its step", rounding["drawing"] is None and rounding["step"]["kind"] == "sized", rounding)

    def corner(d, x, y, to):
        def change(geometry):
            for g in geometry:
                for k in ("a", "b"):
                    p = at(d, g[k])
                    if abs(p.x - x) < 1e-6 and abs(p.y - y) < 1e-6:
                        q = V(*to, p.z) - V(*d["origin"])
                        g[k] = [q.dot(V(*d["x"])), q.dot(V(*d["y"]))]
        return change
    entry = tried(s, board, edit(own, "b", corner(own, 200, 80, (230, 95))))
    shape = s.model.world_shape(s.model.body("b"))
    check("a corner dragged out takes its rounding with it", entry["status"] == "ok" and shape.BoundBox.XMax > 215
          and any(isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - 6) < 1e-6 for f in shape.Faces), (entry, shape.BoundBox))
    check("the mortise stayed where it was", not shape.isInside(V(55, 25, 16), 1e-3, True))
    import object_properties
    shown = object_properties.inspect(s.model, "b")["summary"]["values"]
    check("Properties doesn't call it a rectangle any more", not any(
        f.get("key") == "shape.width" for sec in shown for f in sec.get("fields", [])), shown[:1])

    def longer(d, dx):
        def change(geometry):
            for g in geometry:
                for k in ("a", "b"):
                    if abs(at(d, g[k]).x - 200) < 1e-6:
                        step = V(dx, 0, 0)
                        g[k] = [g[k][0] + step.dot(V(*d["x"])), g[k][1] + step.dot(V(*d["y"]))]
        return change
    entry = tried(s, board, edit(own, "b", longer(own, 25)))
    values = [f["value"] for sec in object_properties.inspect(s.model, "b")["summary"]["values"] for f in sec.get("fields", [])
              if isinstance(f.get("value"), float)]
    check("a side dragged keeps it a rectangle, 225 long", entry["status"] == "ok" and any(abs(v - 225) < 1e-6 for v in values),
          (entry, values))
    entry = tried(s, board, edit(wall, "b", corner(wall, 40, 20, (30, 15))))
    check("a mortise's corner moves alone", entry["status"] == "ok" and not s.model.world_shape(s.model.body("b")).isInside(
        V(33, 17, 15), 1e-3, True), entry)

    # ---------- a sketch William changed in FreeCAD ----------
    s = model("by_hand", leg_ops())
    sk = s.model.doc.getObject(d["object"]).Profile[0]
    d3 = opened(s, "leg", name=d["object"])["drawing"]
    shank = next(g for g in d3["geometry"] if g["kind"] == "line" and all(at(d3, g[k]).x > 19 and at(d3, g[k]).z > 69 for k in ("a", "b")))
    sk.addConstraint(Sketcher.Constraint("Distance", shank["was"], 50.0))
    sk.renameConstraint(sk.ConstraintCount - 1, "Shank")
    sk.addConstraint(Sketcher.Constraint("Block", next(g["was"] for g in d3["geometry"] if g["kind"] == "arc")))
    guide = sk.addGeometry(Part.LineSegment(V(0, 40, 0), V(30, 40, 0)), True)
    s.model.doc.recompute()
    d3 = opened(s, "leg", name=d["object"])["drawing"]
    check("a construction line drawn in FreeCAD isn't part of the outline", len(d3["geometry"]) == 6 and d3["count"] == 7, d3)

    def longer_top(geometry):
        for g in geometry:
            for k in ("a", "b"):
                if at(d3, g[k]).z > 119:
                    g[k] = [g[k][0] + 10 * V(*d3["x"]).z, g[k][1]]
    was = vol(s, "leg")
    entry = tried(s, leg_ops(), edit(d3, "leg", longer_top))
    sk = s.model.doc.getObject(d["object"]).Profile[0]
    check("a size typed there takes its new value", entry["status"] == "ok" and abs(sk.getDatum("Shank").Value - 60) < 1e-6
          and abs(vol(s, "leg") - was - math.pi * 400 * 10) < 1, (entry, vol(s, "leg") - was))
    check("the construction line is still there", sk.getConstruction(guide) and sk.solve() == 0)
    entry = tried(s, leg_ops(), edit(d3, "leg", fatter))
    sk = s.model.doc.getObject(d["object"]).Profile[0]
    check("a line blocked there gives way when it is the one dragged", entry["status"] == "ok" and sk.solve() == 0
          and s.model.world_shape(s.model.body("leg")).isInside(V(29.9, 0, 60), 1e-3, True), entry)
    s.sync(leg_ops())
    sk = s.model.doc.getObject(d["object"]).Profile[0]
    sk.setExpression("Constraints.Shank", "25 mm * 2")
    s.model.doc.recompute()
    with ctx.not_checking():        # the formula is in the FreeCAD file alone: a fresh build from the ops can't have it
        entry = tried(s, leg_ops(), edit(d3, "leg", longer_top))
    check("a length that is a formula is refused, naming it", entry["status"] != "ok" and "formula" in entry["error"], entry)

    # ---------- curves keep their ends together ----------
    poles = [[0, 0, 0], [20, 40, 0], [60, 40, 0], [100, 0, 0]]
    c = bspline([V(*p) for p in poles])
    along = [list(c.value(c.FirstParameter + (c.LastParameter - c.FirstParameter) * i / 16)) for i in range(16)]
    hump = [dict(id="k1", type="curve", plane=dict(origin=poles[0], normal=Z), poles=poles),
            dict(id="k2", type="line", plane=dict(origin=poles[-1], normal=Z), end=poles[0]),
            dict(id="k3", type="new_board", distance=10, body="hump",
                 target=dict(region=dict(outline=along + [poles[-1]], holes=[], normal=Z, lines=["k1", "k2"])))]
    s = Session(os.path.join(tmp, "hump.FCStd"), fresh=True)
    s.sync(hump)
    got = opened(s, "hump")["drawing"] if s.applied[-1].get("status") == "ok" else None
    check("a curved board opens its curve and its side", got and sorted(g["kind"] for g in got["geometry"]) == ["curve", "line"],
          (s.applied[-1], got))

    def end_out(geometry):
        for g in geometry:
            for hold in ([(g["poles"], k) for k in range(len(g["poles"]))] if g["kind"] == "curve" else [(g, "a"), (g, "b")]):
                if abs(at(got, hold[0][hold[1]]).x - 100) < 1e-6:
                    q = V(120, -10, at(got, hold[0][hold[1]]).z) - V(*got["origin"])
                    hold[0][hold[1]] = [q.dot(V(*got["x"])), q.dot(V(*got["y"]))]
    entry = tried(s, hump, edit(got, "hump", end_out))
    after = opened(s, "hump")["drawing"]
    ends = [p for g in after["geometry"] for p in ([g["poles"][0], g["poles"][-1]] if g["kind"] == "curve" else [g["a"], g["b"]])]
    check("a curve's end and the side that meets it move together", entry["status"] == "ok" and all(
        sum(math.dist(p, q) < 1e-6 for q in ends) == 2 for p in ends) and abs(s.model.world_shape(s.model.body("hump")).BoundBox.XMax - 120) < 0.01, (entry, ends))

    def straight(geometry):
        curve = next(g for g in geometry if g["kind"] == "curve")
        tip = [curve["poles"][1][0], curve["poles"][1][1]]
        return [g for g in geometry if g is not curve] + [dict(kind="line", a=curve["poles"][0], b=tip), dict(kind="line", a=tip, b=curve["poles"][-1])]
    entry = tried(s, hump, edit(got, "hump", straight))
    sk = s.model.board(s.model.body("hump")).definition.Tip.Profile[0]
    check("a curve taken out leaves none of its control points behind", entry["status"] == "ok" and len(sk.Geometry) == 3
          and not any(g.TypeId == "Part::GeomCircle" for g in sk.Geometry), (entry, [g.TypeId for g in sk.Geometry]))

    # ---------- a ball on the leg's end (H861), and a row with one copy's own hole ----------
    ball = leg_ops() + [dict(id="rvb", type="revolve", kind="sphere", center=[0, 0, 130], diameter=20, normal=Z, support="leg",
                             ties=dict(drawn_on_face=True, move_unties=True), body="ball")]
    s = model("ball", ball)
    db = opened(s, "leg", name=opened(s, "leg", [20, 0, 30], [1, 0, 0])["drawing"]["object"])["drawing"]

    def taller(geometry):
        for g in geometry:
            for k in ("a", "b"):
                if at(db, g[k]).z > 119:
                    g[k] = [g[k][0] + 10 * V(*db["x"]).z, g[k][1]]
    with ctx.affects("ball"):
        entry = tried(s, ball, edit(db, "leg", taller))
    box = s.model.world_shape(s.model.body("ball")).BoundBox
    check("a ball sitting on the leg goes up with its end", entry["status"] == "ok" and abs(box.ZMin - 130) < 1e-3, (entry, box))

    row = [dict(id="r1", type="rect", plane=dict(origin=[0, 0, 0], normal=Z), size=[60, 80]),
           dict(id="n1", type="new_board", target=dict(rect="r1"), distance=20, body="b1"),
           dict(id="mv", type="move", targets=["b1"], vector=[100, 0, 0], copy=True, count=2, new_ids=["b2", "b3"]),
           dict(id="h2", type="hole", face=dict(body="b2", normal=Z, point=[130, 40, 20]), center=[130, 40, 20], diameter=8,
                depth_type="through", outside=True)]
    s = model("row", row)
    dr = opened(s, "b2", [130, 0, 10], [0, -1, 0])["drawing"]
    check("a row's copy opens the outline they share, where that copy is", dr and min(at(dr, g["a"]).x for g in dr["geometry"]) > 99, dr)

    def deeper(geometry):
        for g in geometry:
            for k in ("a", "b"):
                p = at(dr, g[k])
                if abs(p.y - 80) < 1e-6:
                    q = V(p.x, 100, p.z) - V(*dr["origin"])
                    g[k] = [q.dot(V(*dr["x"])), q.dot(V(*dr["y"]))]
    with ctx.affects("b1", "b2", "b3"):
        entry = tried(s, row, edit(dr, "b2", deeper))
    size = {b: vol(s, b) for b in ("b1", "b2", "b3")}
    check("every copy takes the new outline, and the one hole stays in its copy", entry["status"] == "ok"
          and abs(size["b1"] - 120000) < 1 and abs(size["b3"] - 120000) < 1
          and abs(size["b2"] - (120000 - math.pi * 16 * 20)) < 1, (entry, size))

    # ---------- every face, picked on the window's mesh, on every copy (H875) ----------
    taper = [line("l1", (0, 0), (12, 0)), line("l2", (12, 0), (20, 50))] + leg_ops()[2:] + COVE
    turn = dict(id="row", type="rotate", targets=["leg"], centre=[-80, 0, 0], axis=Z, angle=120, copy=True, count=2,
                new_ids=["leg2", "leg3"])
    nick = [dict(id="c2", type="circle", plane=dict(normal=FRONT, origin=[20, 0, 85]), radius=3),
            dict(id="rv3", type="revolve", kind="profile", cut=True, into="leg", outside=True, axis=dict(point=[0, 0, 0], direction=Z),
                 profile=dict(drawing=["c2"], normal=FRONT, areas=[[20, 0, 85]]))]
    lean = dict(id="lean", type="rotate", targets=["leg", "leg2", "leg3"], centre=[-80, 0, 0], axis=[1, 0, 0], angle=35)
    away = dict(id="away", type="move", targets=["leg", "leg2", "leg3"], vector=[30, -40, 15])
    other_side = dict(id="mir", type="mirror", targets=["leg"], new_ids=["leg2"], group="g", plane=dict(point=[60, 0, 0], normal=[1, 0, 0]))

    def wrong_faces(s, bids):
        """The faces that open another drawing than their own: a cove its circle, any other the leg's outline."""
        wrong = []
        for bid in bids:
            for f in s.model.board(bid).world_shape().Faces:
                small = round(getattr(f.Surface, "MinorRadius", 0.0), 3)
                want = ("circle", small) if small in (3.0, 4.0) else ("outline", 6)
                points, triangles = f.tessellate(mesh_sag(f))
                for a, b, c in triangles[::max(1, len(triangles) // 12)]:
                    p, n = (points[a] + points[b] + points[c]) / 3, (points[b] - points[a]).cross(points[c] - points[a])
                    if n.Length < 1e-9:
                        continue
                    n = n.normalize() * (1 if n.dot(f.normalAt(*f.Surface.parameter(p))) > 0 else -1)
                    found = opened(s, bid, list(p), list(n))
                    g = (found["drawing"] or {}).get("geometry", [])
                    got = ("circle", round(g[0]["radius"], 3)) if len(g) == 1 and g[0]["kind"] == "circle" else ("outline", len(g))
                    if got != want:
                        wrong.append((bid, type(f.Surface).__name__, [round(v, 2) for v in p], want, got, found["reason"]))
        return wrong
    legs = ["leg", "leg2", "leg3"]
    for name, ops, bids in (("a row of legs", taper + [turn], legs), ("a row turned and moved", taper + [turn, lean, away], legs),
                            ("a cove on one leg only", taper + [turn] + nick, legs), ("a mirrored leg", taper + [other_side], legs[:2])):
        s = model(name, ops)
        wrong = wrong_faces(s, bids)
        check(f"{name}: every face opens its own drawing", not wrong, (len(wrong), wrong[:4]))
    s = model("a size from a formula", taper + [turn])
    sk = s.model.doc.getObject(opened(s, "leg", [16, 0, 100], [1, 0, 0])["drawing"]["object"]).Profile[0]
    sized = [i for i, c in enumerate(sk.Constraints) if c.Type in ("Radius", "Diameter")]
    check("the cove's circle has a size to make a formula", len(sized) == 1, [c.Type for c in sk.Constraints])
    sk.setExpression(f"Constraints[{sized[0]}]", "2 mm * 2" if sk.Constraints[sized[0]].Type == "Radius" else "4 mm * 2")
    s.model.doc.recompute()
    wrong = wrong_faces(s, legs)
    check("a size from a formula: every face opens its own drawing", not wrong, (len(wrong), wrong[:4]))
