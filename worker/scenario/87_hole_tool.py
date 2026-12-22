"""Hole (T311, H414): a `hole` op drills one FreeCAD PartDesign::Hole, on a placed point sketch, into a board's face.

A 600 x 400 x 18 plank: each wood-screw preset with an 82 degree countersink, through, removes the cylinder plus
the cone's frustum (FreeCAD's custom countersink runs from the head diameter down to the clearance hole, probes/
H414-hole-cuts); 90 degrees, a counterbore, a plain Custom hole and blind holes likewise, to 0.01 mm^3. The Hole is
the Body's Tip, labelled as a person would (`Screw hole #8`, `Hole 6 mm`), ThreadType None, ModelThread False,
custom cut values. A through hole drilled up from the bottom stays through when resize_stock thickens the board
(ThroughAll); a linked copy's hole goes into the shared definition (both copies lose it); on a wedge's 30 degree top
the hole's axis follows the face's normal; a fillet made first stays the Tip (H394). A centre off the face, an
unknown board and a counterbore narrower than its hole are refused, saying why, leaving no sketch or Hole. Saved,
reopened and rebuilt from the journal, the hole has the same volume and native properties; undone, nothing stays.
Round sides (T336, probes/T336-curved-hole): a 60 mm dowel takes holes at two azimuths, plain and countersunk,
blind and through, each square to the surface (its wall's axis through the picked point along the surface normal)
and removing what the same drill cut from the exact cylinder removes, to 0.1%; a pick on a mesh facet (0.05 mm
inside, its normal 5 degrees off) drills the same hole; a turned dowel drills square too; a tapered (lofted) side is
refused naming it, a pick between top and side refused, leaving nothing; undone, redone, saved, reopened and rebuilt
from the journal, the same."""
import math
import os
from contextlib import closing

from naming import step_of
from object_properties import describe
from scenario.context import face, ok, only
from session import Session

requires = ()

X, Y = 5200.0, 3000.0           # away from the fixture
T = 18.0
PLANK = [{"id": "hl_r", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [X, Y, 0]}, "size": [600, 400]},
         {"id": "hl_p", "type": "new_board", "target": {"rect": "hl_r"}, "distance": T, "body": "hl"}]
TOP = face("hl", [0, 0, 1], [X + 300, Y + 200, T])
SCREWS = {"#6": (3.6, 6.6), "#8": (4.4, 8.1), "#10": (4.8, 9.5), "#12": (5.6, 10.8)}


def hole(oid, centre, d, *, on=None, depth_type="through", depth=None, cut="plain", cut_d=None, cut_depth=None,
         angle=None, preset=""):
    op = {"id": oid, "type": "hole", "face": on or face("hl", [0, 0, 1], centre), "center": list(centre), "diameter": d, "depth_type": depth_type,
          "cut_type": cut, "preset": preset}
    for k, v in (("depth", depth), ("cut_diameter", cut_d), ("cut_depth", cut_depth), ("cut_angle", angle)):
        if v is not None:
            op[k] = v
    return op


def removed(d, length, cut="plain", cut_d=0.0, cut_depth=0.0, angle=82.0):
    """What the hole takes out: the drilled cylinder, with the countersink's frustum or the counterbore's step."""
    r = d / 2
    if cut == "countersink":
        R = cut_d / 2
        k = (R - r) / math.tan(math.radians(angle) / 2)
        return math.pi * r * r * (length - k) + math.pi * k / 3 * (R * R + R * r + r * r)
    if cut == "counterbore":
        R = cut_d / 2
        return math.pi * R * R * cut_depth + math.pi * r * r * (length - cut_depth)
    return math.pi * r * r * length


def _holes(model, bid):
    dfn = model.definition(model.body(bid))
    return [o for o in dfn.Group if o.TypeId == "PartDesign::Hole"]


def _leftovers(doc, oid):
    return [o.Name for o in doc.Objects if getattr(o, "SSOp", "") == oid
            or (o.TypeId == "Sketcher::SketchObject" and o.Label.endswith(" sketch") and "ole" in o.Label)]


def run(ctx):
    FIX = ctx.FIX
    c0 = (X + 300, Y + 200, T)

    def drilled(want, label, cut="None", n=3, bid="hl", vol0=600 * 400 * T):
        def check(st, a, b):
            m = ctx.S.model
            hs = _holes(m, bid)
            h = hs[0] if hs else None
            lost = vol0 - b["boards"][bid]["vol"]
            out = [ok(st, n), only(a, b, {bid}),
                   ("one PartDesign::Hole, the Body's Tip", len(hs) == 1 and m.body(bid).Tip == h,
                    [o.Name for o in hs]),
                   ("the volume drops by the hole, within 0.01 mm^3", abs(lost - want) < 0.01, (round(lost, 4), round(want, 4)))]
            if h is not None:
                sk = h.Profile[0]
                out += [("labelled as a person would", h.Label == label and sk.Label == label + " sketch", (h.Label, sk.Label)),
                        ("plain custom values: no thread, none modelled",
                         h.ThreadType == "None" and not h.ModelThread and h.HoleCutCustomValues and h.HoleCutType == cut,
                         (h.ThreadType, h.ModelThread, h.HoleCutCustomValues, h.HoleCutType)),
                        ("a placed sketch with one point", sk.MapMode == "Deactivated" and len(sk.Geometry) == 1
                         and type(sk.Geometry[0]).__name__ == "Point", (sk.MapMode, sk.Geometry))]
                step = step_of(h, 1)
                want_detail = (label[len("Screw hole "):], []) if label.startswith("Screw hole ") else ("{0}", [h.Diameter.Value])
                out.append(("History names it Screw hole, with its preset or diameter",
                            step["label"] == "Screw hole" and (step["detail"], step["detail_mm"]) == want_detail, step))
                row = next((r for r in describe(h)["fields"] if r["path"] == "ModelThread"), {})
                rows = {r["path"]: r for r in describe(h)["fields"]}
                out.append(("Properties shows ModelThread, with the note that it is slow",
                            row.get("value") == "False" and "0.6 to 1.6 s" in row.get("note", ""), row))
                out.append(("and the way to opt in is editable there (ThreadType)", rows.get("ThreadType", {}).get("editable"),
                            {k: rows.get(k, {}).get("editable") for k in ("ThreadType", "Threaded", "ModelThread", "ThreadSize")}))
            return out
        return check

    for name, (d, head) in SCREWS.items():
        ctx.step(f"hole: {name} countersunk through, 82 degrees", FIX + PLANK + [
            hole("hl_h", c0, d, cut="countersink", cut_d=head, angle=82, preset=name)],
            drilled(removed(d, T, "countersink", head, angle=82), f"Screw hole {name}", "Countersink"))
    ctx.step("hole: #8 countersunk at 90 degrees", FIX + PLANK + [
        hole("hl_h", c0, 4.4, cut="countersink", cut_d=8.1, angle=90, preset="#8")],
        drilled(removed(4.4, T, "countersink", 8.1, angle=90), "Screw hole #8", "Countersink"))
    ctx.step("hole: #8 counterbored 6 mm", FIX + PLANK + [
        hole("hl_h", c0, 4.4, cut="counterbore", cut_d=8.1, cut_depth=6, preset="#8")],
        drilled(removed(4.4, T, "counterbore", 8.1, 6), "Screw hole #8", "Counterbore"))
    ctx.step("hole: Custom 6 mm plain through", FIX + PLANK + [hole("hl_h", c0, 6, preset="Custom")],
             drilled(removed(6, T), "Hole 6 mm"))
    ctx.step("hole: blind 10 mm, flat bottom", FIX + PLANK + [hole("hl_h", c0, 6, depth_type="blind", depth=10)],
             drilled(removed(6, 10), "Hole 6 mm"))
    ctx.step("hole: blind 15 mm, countersunk", FIX + PLANK + [
        hole("hl_h", c0, 4.4, depth_type="blind", depth=15, cut="countersink", cut_d=8.1, angle=82, preset="#8")],
        drilled(removed(4.4, 15, "countersink", 8.1, angle=82), "Screw hole #8", "Countersink"))

    end = (X + 600, Y + 200, T / 2)            # a face looking along X: its sketch needs another x direction (T336)
    ctx.step("hole: into the end of the plank, along X", FIX + PLANK + [
        hole("hl_h", end, 6, on=face("hl", [1, 0, 0], end))], drilled(removed(6, 600), "Hole 6 mm"))

    # Drilled up from the bottom, through; then the board grows 12 mm thicker at the top: still through.
    bottom = face("hl", [0, 0, -1], [X + 100, Y + 100, 0])
    up = PLANK + [hole("hl_h", (X + 100, Y + 100, 0), 6, on=bottom)]
    ctx.step("hole: through from the bottom face", FIX + up, drilled(removed(6, T), "Hole 6 mm"))
    ctx.step("hole: a through hole stays through when the board gets thicker", FIX + up + [
        {"id": "hl_rs", "type": "resize_stock", "target": {"face": face("hl", (0, 0, 1), (X + 300, Y + 200, T))},
         "distance": 12.0}], lambda st, a, b: [
        ok(st, 4),
        ("30 mm thick, the hole all the way through", b["boards"]["hl"]["box"][5] == 30.0
         and abs(600 * 400 * 30 - b["boards"]["hl"]["vol"] - removed(6, 30)) < 0.01,
         (b["boards"]["hl"]["box"], b["boards"]["hl"]["vol"]))])

    # Drilled through the top, then stepped back and the top pulled up 12 mm (it goes in before the hole, H408):
    # forward again, the hole goes through the new material too, its countersink on the new top (H444, William's
    # bundle 2026-12-10 224951). A blind hole keeps its depth from the face it was drilled on.
    def pulled_after(hole_op):
        return PLANK + [hole_op,
                        {"id": "hl_sb", "type": "set_board_tip", "body": "hl", "step": 1},
                        {"id": "hl_pu", "type": "push_pull", "target": {"face": face("hl", [0, 0, 1], [X + 100, Y + 100, T])},
                         "distance": 12.0},
                        {"id": "hl_sf", "type": "set_board_tip", "body": "hl", "step": 99}]

    def through_new(want, sketch_z, n=6):
        def check(st, a, b):
            hs = _holes(ctx.S.model, "hl")
            z = hs[0].Profile[0].Placement.Base.z if hs else None
            box, vol = b["boards"]["hl"]["box"], b["boards"]["hl"]["vol"]
            return [ok(st, n),
                    ("30 mm thick, the Hole the Body's last step", box[5] == 30.0 and len(hs) == 1
                     and ctx.S.model.body("hl").Tip == hs[0], (box, [h.Name for h in hs])),
                    ("the volume drops by the hole, within 0.01 mm^3", abs(600 * 400 * 30 - vol - want) < 0.01,
                     (round(600 * 400 * 30 - vol, 4), round(want, 4))),
                    (f"its sketch at z = {sketch_z}", z is not None and abs(z - sketch_z) < 1e-6, z)]
        return check
    ctx.step("hole: a pull put in before a through hole, the hole goes through it too", FIX + pulled_after(
        hole("hl_h", c0, 4.4, cut="countersink", cut_d=8.1, angle=82, preset="#8")),
        through_new(removed(4.4, 30, "countersink", 8.1, angle=82), 30.0))
    ctx.step("hole: a pull put in before a blind hole, it keeps its depth from the face it was drilled on",
             FIX + pulled_after(hole("hl_h", c0, 6, depth_type="blind", depth=10)), through_new(removed(6, 10), T))

    # A linked copy: the hole goes into the shared definition, so both copies have it.
    copy = PLANK + [{"id": "hl_c", "type": "move", "targets": ["hl"], "vector": [0, 600, 0], "copy": True,
                     "new_ids": ["hl_copy"]}]
    on_copy = face("hl_copy", [0, 0, 1], [X + 300, Y + 800, T])
    want = 600 * 400 * T - removed(6, T)
    ctx.step("hole: a linked copy's hole is every copy's", FIX + copy + [
        hole("hl_h", (X + 50, Y + 650, T), 6, on=on_copy)], lambda st, a, b: [
        ok(st, 4),
        ("the copy is drilled", abs(b["boards"]["hl_copy"]["vol"] - want) < 0.01, b["boards"]["hl_copy"]["vol"]),
        ("the original follows", abs(b["boards"]["hl"]["vol"] - want) < 0.01, b["boards"]["hl"]["vol"]),
        ("one Hole, in the shared definition", len(_holes(ctx.S.model, "hl_copy")) == 1, _holes(ctx.S.model, "hl_copy"))],
        affects={"hl"})

    # Screw holes go last (T415): a Hole drilled after a fillet goes on top of it.
    rounded = PLANK + [{"id": "hl_f", "type": "fillet", "radius": 3,
                        "targets": [{"body": "hl", "a": [X, Y, T], "b": [X + 600, Y, T]}]}]

    def before_fillet(st, a, b):
        m = ctx.S.model
        tip = m.body("hl").Tip
        lost = a["boards"]["hl"]["vol"] - b["boards"]["hl"]["vol"] if "hl" in a["boards"] else None
        return [ok(st, 4), ("the Hole is the Tip, the Fillet under it", tip.TypeId == "PartDesign::Hole"
                            and any(o.TypeId == "PartDesign::Fillet" for o in tip.OutListRecursive), tip.TypeId),
                ("still rounded and drilled", abs(600 * 400 * T - (9 - 9 * math.pi / 4) * 600 - removed(6, T)
                                                  - b["boards"]["hl"]["vol"]) < 0.5, (lost, b["boards"]["hl"]["vol"]))]
    ctx.step("hole: on a filleted board, the hole goes last (T415)", FIX + rounded + [hole("hl_h", c0, 6)], before_fillet)

    # A wedge's 30 degree top: the hole drills along the face's normal.
    rise = 300 * math.tan(math.radians(30))
    pts = [[X, Y - 600, 0], [X + 300, Y - 600, 0], [X + 300, Y - 600, 50], [X, Y - 600, 50 + rise], [X, Y - 600, 0]]
    wedge = []
    for i, (p, q) in enumerate(zip(pts, pts[1:])):
        op = {"id": f"hl_w{i}", "type": "line", "plane": {"origin": p, "normal": [0, 1, 0]}, "end": q}
        if i == len(pts) - 2:
            op["outline"] = pts[:-1]
        wedge.append(op)
    wedge.append({"id": "hl_wp", "type": "new_board", "target": {"rect": "hl_w3"}, "distance": 100, "body": "hl_wedge"})
    s30, c30 = math.sin(math.radians(30)), math.cos(math.radians(30))
    slope = (s30, 0, c30)
    centre = (X + 150, Y - 550, 50 + rise - 150 * math.tan(math.radians(30)))

    def slanted(st, a, b):
        shape = ctx.S.model.world_shape(ctx.S.model.body("hl_wedge"))
        axes = [f.Surface.Axis for f in shape.Faces if type(f.Surface).__name__ == "Cylinder"]
        return [ok(st, 6), ("one hole wall, its axis along the face's normal",
                            len(axes) == 1 and abs(abs(axes[0].dot(ctx_vec(slope))) - 1) < 1e-6, axes),
                ("a hole's worth removed", b["boards"]["hl_wedge"]["vol"] < (300 * 50 + 150 * rise) * 100 - 100,
                 b["boards"]["hl_wedge"]["vol"])]
    ctx.step("hole: on a 30 degree face, square to it", FIX + wedge + [
        hole("hl_h", centre, 6, on=face("hl_wedge", slope, centre))], slanted)

    # Refusals: saying why, leaving nothing behind (G10).
    def refused(words):
        def check(st, a, b):
            e = st[-1]
            return [("refused", e["status"] == "failed", e),
                    (f"saying why ({words})", words in e.get("message", ""), e.get("message")),
                    ("no sketch or Hole left behind", not _leftovers(ctx.S.doc, "hl_h"), _leftovers(ctx.S.doc, "hl_h"))]
        return check
    ctx.step("hole: a centre off the face is refused", FIX + PLANK + [hole("hl_h", (X + 900, Y + 200, T), 6, on=TOP)],
             refused("isn't on that face"))
    ctx.step("hole: a face of no board is refused", FIX + PLANK + [
        hole("hl_h", c0, 6, on=face("nope", [0, 0, 1], c0))], refused("unknown body"))
    ctx.step("hole: a counterbore narrower than its hole is refused", FIX + PLANK + [
        hole("hl_h", c0, 6, cut="counterbore", cut_d=5, cut_depth=3)], refused("must be wider than the hole"))
    ctx.step("hole: undone, nothing stays", FIX + PLANK, lambda st, a, b: [
        ("no Hole, no hole sketch", not _leftovers(ctx.S.doc, "hl_h")
         and not [o for o in ctx.S.doc.Objects if o.TypeId == "PartDesign::Hole"], _leftovers(ctx.S.doc, "hl_h"))])

    # Saved, reopened and rebuilt from the journal: the same hole (P42).
    ops = PLANK + [hole("hl_h", c0, 4.4, cut="countersink", cut_d=8.1, angle=82, preset="#8"),
                   hole("hl_h2", (X + 100, Y + 100, T), 6, depth_type="blind", depth=12, cut="counterbore",
                        cut_d=10, cut_depth=4)]
    props = ("Diameter", "DepthType", "Depth", "DrillPoint", "HoleCutType", "HoleCutDiameter", "HoleCutDepth",
             "HoleCutCountersinkAngle", "HoleCutCustomValues", "ThreadType", "ModelThread", "Label")

    def native(sess):
        return {h.SSOp: {p: str(getattr(h, p)) for p in props} for h in _holes(sess.model, "hl")}

    path = os.path.join(ctx.TESTDIR, "hole-reopen.FCStd")
    with closing(Session(path, fresh=True)) as s:
        s.sync(ops)
        vol = s.model.world_shape(s.model.body("hl")).Volume
        live = native(s)
        s.save()
    with closing(Session(path)) as s:
        reopened = native(s)
        vol2 = s.model.world_shape(s.model.body("hl")).Volume
        journal = [e["op"] for e in s.applied] if s.applied and "op" in s.applied[0] else ops
    with closing(Session("")) as s:              # a rebuild: the journal's ops into an empty document
        s.sync(journal)
        rebuilt = native(s)
        vol3 = s.model.world_shape(s.model.body("hl")).Volume
    want = 600 * 400 * T - removed(4.4, T, "countersink", 8.1, angle=82) - removed(6, 12, "counterbore", 10, 4)
    ctx.check("hole: saved and reopened, the same volume", abs(vol - want) < 0.01 and abs(vol2 - vol) < 1e-6,
              (vol, vol2, want))
    ctx.check("hole: saved and reopened, the same native properties", len(live) == 2 and reopened == live,
              (live, reopened))
    ctx.check("hole: rebuilt from the journal, the same hole", rebuilt == live and abs(vol3 - vol) < 1e-6,
              (rebuilt, vol3))
    round_sides(ctx)
    modelled_thread(ctx)


DX, DY, DR, DH = X + 1200.0, Y + 200.0, 30.0, 80.0          # the dowel: radius 30, 80 tall, standing at (DX, DY, 0)
DOWEL = [{"id": "hl_dc", "type": "circle", "plane": {"origin": [DX, DY, 0], "normal": [0, 0, 1]}, "radius": DR},
         {"id": "hl_dp", "type": "new_board", "target": {"rect": "hl_dc"}, "distance": DH, "body": "hl_dowel"}]


def _round_pick(deg, z):
    """A point on the dowel's side at azimuth `deg`, height z, and the surface's outward normal there."""
    a = math.radians(deg)
    n = (math.cos(a), math.sin(a), 0.0)
    return (DX + DR * n[0], DY + DR * n[1], z), n


def _drill(p, n, d, length, cut="plain", cut_d=0.0, angle=82.0):
    """The hole as a plain solid from `p` along -n: the independent answer FreeCAD's Hole is held to."""
    import FreeCAD as App
    import Part
    P, N = App.Vector(*p), App.Vector(*n)
    back = P + N * 1.0                                   # starts outside the face, so nothing is left at the mouth
    solid = Part.makeCylinder(d / 2, length + 1.0, back, N * -1)
    if cut == "countersink":
        k = (cut_d - d) / 2 / math.tan(math.radians(angle) / 2)
        cone = Part.makeCone(cut_d / 2, d / 2, k, P, N * -1)
        solid = solid.fuse([cone, Part.makeCylinder(cut_d / 2, 1.0, back, N * -1)])
    return solid


def round_sides(ctx):
    """T336: holes into a dowel's round side, see the module docstring."""
    import FreeCAD as App
    import Part
    FIX = ctx.FIX
    full = math.pi * DR * DR * DH

    def square(p, n, d, cut="plain", cut_d=0.0, angle=82.0, length=None, dowel=None, bid="hl_dowel", n_ops=3):
        dowel = dowel or Part.makeCylinder(DR, DH, App.Vector(DX, DY, 0))
        want = dowel.common(_drill(p, n, d, length or 4 * DR, cut, cut_d, angle)).Volume

        def check(st, a, b):
            shape = ctx.S.model.world_shape(ctx.S.model.body(bid))
            lost = dowel.Volume - shape.Volume
            walls = [f.Surface for f in shape.Faces
                     if type(f.Surface).__name__ == "Cylinder" and abs(f.Surface.Radius - d / 2) < 1e-6]
            P, N = App.Vector(*p), App.Vector(*n)
            on_axis = [w for w in walls if abs(abs(w.Axis.dot(N)) - 1) < 1e-6
                       and ((P - w.Center) - w.Axis * (P - w.Center).dot(w.Axis)).Length < 1e-4]
            return [ok(st, n_ops), only(a, b, {bid}),
                    ("one hole wall, its axis through the pick along the surface normal",
                     len(walls) == 1 and len(on_axis) == 1, [(w.Center, w.Axis) for w in walls]),
                    # Two round faces meet along curves OCC approximates, so two exact-looking booleans differ by up to
                    # 0.07% here (the native probe's 912.2754 mm^3 is Napkin's to the digit); a hole 5 degrees off
                    # still fails the axis check above.
                    ("removes what the same drill takes from the exact cylinder, within 0.1%",
                     abs(lost - want) < 1e-3 * want, (round(lost, 4), round(want, 4))),
                    ("one PartDesign::Hole", len(_holes(ctx.S.model, bid)) == 1, _holes(ctx.S.model, bid))]
        return check

    p1, n1 = _round_pick(math.degrees(math.atan2(0.8, 0.6)), 40.0)      # the probe's point, (18, 24, 40) from the axis
    p2, n2 = _round_pick(200.0, 25.0)
    for (p, n) in ((p1, n1), (p2, n2)):
        at = f"{round(math.degrees(math.atan2(n[1], n[0])))} degrees"
        side = face("hl_dowel", n, p)
        ctx.step(f"hole: round side at {at}, #8 plain through", FIX + DOWEL + [
            hole("hl_h", p, 4.4, on=side, preset="#8")], square(p, n, 4.4))
        ctx.step(f"hole: round side at {at}, #8 countersunk through", FIX + DOWEL + [
            hole("hl_h", p, 4.4, on=side, cut="countersink", cut_d=8.1, angle=82, preset="#8")],
            square(p, n, 4.4, "countersink", 8.1))
        ctx.step(f"hole: round side at {at}, blind 15 mm", FIX + DOWEL + [
            hole("hl_h", p, 6, on=side, depth_type="blind", depth=15)], square(p, n, 6, length=15))
        ctx.step(f"hole: round side at {at}, #8 countersunk blind 20 mm", FIX + DOWEL + [
            hole("hl_h", p, 4.4, on=side, depth_type="blind", depth=20, cut="countersink", cut_d=8.1, angle=82,
                 preset="#8")], square(p, n, 4.4, "countersink", 8.1, length=20))

    for deg in (0.0, 180.0):        # one of these is the surface's seam, where its parameter wraps round
        p, n = _round_pick(deg, 60.0)
        ctx.step(f"hole: round side at {int(deg)} degrees (the seam side), #8 plain through", FIX + DOWEL + [
            hole("hl_h", p, 4.4, on=face("hl_dowel", n, p), preset="#8")], square(p, n, 4.4))

    # The window picks on its mesh: a point a little inside the surface, a facet's normal a few degrees off.
    a5 = math.radians(5)
    facet_n = (n1[0] * math.cos(a5) - n1[1] * math.sin(a5), n1[0] * math.sin(a5) + n1[1] * math.cos(a5), 0.0)
    inside = tuple(c - 0.05 * k for c, k in zip(p1, n1))
    ctx.step("hole: a facet's pick on the round side drills square to the real surface", FIX + DOWEL + [
        hole("hl_h", inside, 4.4, on=face("hl_dowel", facet_n, inside), preset="#8")], square(p1, n1, 4.4))

    # A turned dowel (lying along -Y): the hole still goes in square, through the body's placement.
    turned = DOWEL + [{"id": "hl_dt", "type": "rotate", "targets": ["hl_dowel"], "centre": [DX, DY, 0],
                       "axis": [1, 0, 0], "angle": 90}]
    tp, tn = (DX + DR * 0.6, DY - 40.0, DR * 0.8), (0.6, 0.0, 0.8)
    ctx.step("hole: a turned dowel's round side, square to it", FIX + turned + [
        hole("hl_h", tp, 4.4, on=face("hl_dowel", tn, tp), cut="countersink", cut_d=8.1, angle=82, preset="#8")],
        square(tp, tn, 4.4, "countersink", 8.1, dowel=Part.makeCylinder(DR, DH, App.Vector(DX, DY, 0),
                                                                       App.Vector(0, -1, 0)), n_ops=4))

    def refused(words, n_ops):
        def check(st, a, b):
            e = st[-1]
            return [ok(st[:-1], n_ops), ("refused", e["status"] == "failed", e),
                    (f"saying why ({words})", words in e.get("message", ""), e.get("message")),
                    ("the dowel undrilled", not _holes(ctx.S.model, "hl_dowel"), _holes(ctx.S.model, "hl_dowel")),
                    ("no sketch or Hole left behind", not _leftovers(ctx.S.doc, "hl_h"), _leftovers(ctx.S.doc, "hl_h"))]
        return check

    ctx.step("hole: a pick between the top and the round side is refused", FIX + DOWEL + [
        hole("hl_h", (DX + DR, DY, DH), 4.4, on=face("hl_dowel", (0.7071, 0, 0.7071), (DX + DR, DY, DH)))],
        refused("no face of 'hl_dowel'", len(DOWEL)))
    # A loft from a 30 mm circle up to a 15 mm one: a tapered side, not a cylinder.
    LX = DX + 200.0
    taper = [{"id": "hl_t1", "type": "circle", "plane": {"origin": [LX, DY, 0], "normal": [0, 0, 1]}, "radius": 30},
             {"id": "hl_t2", "type": "circle", "plane": {"origin": [LX, DY, 80], "normal": [0, 0, 1]}, "radius": 15},
             {"id": "hl_tl", "type": "loft", "sections": [{"rect": "hl_t1"}, {"rect": "hl_t2"}], "body": "hl_dowel"}]
    k = math.hypot(80, 15)
    tp_ = (LX + 22.5, DY, 40.0)
    ctx.step("hole: a tapered side (not a cylinder) is refused, naming its surface", FIX + taper + [
        hole("hl_h", tp_, 4.4, on=face("hl_dowel", (80 / k, 0, 15 / k), tp_))],
        refused("curved another way", len(taper)))

    # Undone, redone, saved, reopened and rebuilt from the journal: the same hole (P42).
    ops = DOWEL + [hole("hl_h", p1, 4.4, on=face("hl_dowel", n1, p1), cut="countersink", cut_d=8.1, angle=82,
                        preset="#8"),
                   hole("hl_h2", p2, 6, on=face("hl_dowel", n2, p2), depth_type="blind", depth=12)]
    props = ("Diameter", "DepthType", "Depth", "HoleCutType", "HoleCutDiameter", "HoleCutCountersinkAngle", "Label")

    def state(s):
        holes = {h.SSOp: ({p: str(getattr(h, p)) for p in props}, tuple(round(x, 6) for x in h.Profile[0].Placement.Base))
                 for h in _holes(s.model, "hl_dowel")}
        return holes, round(s.model.world_shape(s.model.body("hl_dowel")).Volume, 6)

    path = os.path.join(ctx.TESTDIR, "round-hole-reopen.FCStd")
    with closing(Session(path, fresh=True)) as s:
        s.sync(ops)
        live = state(s)
        s.sync(DOWEL)
        undone = round(s.model.world_shape(s.model.body("hl_dowel")).Volume, 6)
        s.sync(ops)
        redone = state(s)
        s.save()
    with closing(Session(path)) as s:
        reopened = state(s)
        journal = [e["op"] for e in s.applied] if s.applied and "op" in s.applied[0] else ops
    with closing(Session("")) as s:
        s.sync(journal)
        rebuilt = state(s)
    ctx.check("hole: round side, undone, the dowel is whole again", abs(undone - full) < 0.01, (undone, full))
    ctx.check("hole: round side, redone, saved, reopened and rebuilt from the journal, the same holes",
              len(live[0]) == 2 and live[1] < full and redone == live and reopened == live and rebuilt == live,
              (live, redone, reopened, rebuilt))


def modelled_thread(ctx):
    """T516 (H737): turning on a modelled thread through Properties (ThreadType -> Threaded -> ModelThread),
    wrong-order refusals saying what to set first, save/reopen, and undo."""
    from object_properties import inspect as inspect_props

    TX, TY, TT = X + 1600.0, Y + 200.0, 6.0
    base = [{"id": "ht_r", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [TX, TY, 0]}, "size": [40, 40]},
            {"id": "ht_p", "type": "new_board", "target": {"rect": "ht_r"}, "distance": TT, "body": "ht"},
            hole("ht_h", (TX + 20, TY + 20, TT), 6, on=face("ht", [0, 0, 1], [TX + 20, TY + 20, TT]), preset="Custom")]

    def row_of(model, path):
        snap = inspect_props(model, "ht")
        h_obj = next(o for o in snap["objects"] if o["type"] == "PartDesign::Hole")
        return h_obj["name"], next(f for f in h_obj["fields"] if f["path"] == path)

    def prop_op(oid, obj_name, path, value, expected):
        return {"id": oid, "type": "property_edit", "body": "ht", "object": obj_name,
                "property": path, "mode": "value", "value": value, "expected": expected}

    path = os.path.join(ctx.TESTDIR, "hole-thread-reopen.FCStd")
    with closing(Session(path, fresh=True)) as s:
        s.sync(base)
        h_name, r_type = row_of(s.model, "ThreadType")
        _, r_threaded = row_of(s.model, "Threaded")
        _, r_model = row_of(s.model, "ModelThread")
        ctx.check("thread: initially ThreadType editable, Threaded and ModelThread read-only with order notes",
                  r_type["editable"] and not r_threaded["editable"] and not r_model["editable"]
                  and "ThreadType" in r_threaded.get("note", "")
                  and "ThreadType" in r_model.get("note", "") and "0.6 to 1.6 s" in r_model.get("note", ""),
                  (r_type.get("editable"), r_threaded, r_model))

        # Wrong order while ThreadType is None: both Threaded and ModelThread refused with what to set first.
        s.sync(base + [prop_op("ht_bad_t", h_name, "Threaded", "true",
                               {"value": r_threaded["value"], "expression": ""})])
        st_bad_t = s.status()[-1]
        ctx.check("thread: Threaded before ThreadType is refused saying what to set first",
                  st_bad_t["status"] == "failed" and "ThreadType" in st_bad_t.get("message", ""),
                  st_bad_t)
        s.sync(base + [prop_op("ht_bad_m", h_name, "ModelThread", "true",
                               {"value": r_model["value"], "expression": ""})])
        st_bad_m = s.status()[-1]
        ctx.check("thread: ModelThread before ThreadType is refused saying what to set first",
                  st_bad_m["status"] == "failed" and "ThreadType" in st_bad_m.get("message", ""),
                  st_bad_m)

        # Step 1: ThreadType = ISOMetricProfile
        op1 = prop_op("ht_e1", h_name, "ThreadType", "ISOMetricProfile",
                      {"value": r_type["value"], "expression": ""})
        s.sync(base + [op1])
        st1 = s.status()[-1]
        _, r_threaded1 = row_of(s.model, "Threaded")
        _, r_model1 = row_of(s.model, "ModelThread")
        ctx.check("thread: ThreadType=ISOMetricProfile accepted, unlocks Threaded",
                  st1["status"] == "ok" and r_threaded1["editable"]
                  and "Threaded" in r_model1.get("note", ""),
                  (st1, r_threaded1.get("editable"), r_model1.get("note", "")))

        # Wrong order: ModelThread before Threaded is refused instead of silently doing nothing.
        s.sync(base + [op1, prop_op("ht_bad_m2", h_name, "ModelThread", "true",
                                     {"value": r_model1["value"], "expression": ""})])
        st_bad_m2 = s.status()[-1]
        ctx.check("thread: ModelThread before Threaded is refused saying what to set first",
                  st_bad_m2["status"] == "failed" and "Threaded" in st_bad_m2.get("message", ""),
                  st_bad_m2)

        # Step 2: Threaded = true
        op2 = prop_op("ht_e2", h_name, "Threaded", "true",
                      {"value": r_threaded1["value"], "expression": ""})
        s.sync(base + [op1, op2])
        st2 = s.status()[-1]
        _, r_model2 = row_of(s.model, "ModelThread")
        shape2 = s.model.world_shape(s.model.body("ht"))
        faces2, vol2 = len(shape2.Faces), shape2.Volume
        ctx.check("thread: Threaded=true accepted, clears order warning on ModelThread",
                  st2["status"] == "ok" and r_model2["editable"]
                  and "Set Threaded" not in r_model2.get("note", ""),
                  (st2, r_model2))

        # Step 3: ModelThread = true
        op3 = prop_op("ht_e3", h_name, "ModelThread", "true",
                      {"value": r_model2["value"], "expression": ""})
        s.sync(base + [op1, op2, op3])
        st3 = s.status()[-1]
        h = _holes(s.model, "ht")[0]
        shape3 = s.model.world_shape(s.model.body("ht"))
        faces3, vol3 = len(shape3.Faces), shape3.Volume
        ctx.check("thread: ModelThread=true builds a real helical thread",
                  st3["status"] == "ok" and h.ThreadType == "ISOMetricProfile"
                  and h.Threaded and h.ModelThread and h.isValid()
                  and faces3 > faces2 and abs(vol3 - vol2) > 1.0,
                  (st3, h.ThreadType, h.Threaded, h.ModelThread, faces2, faces3, round(vol2, 3), round(vol3, 3)))
        s.save()

    # Reopen: the modelled thread persists.
    with closing(Session(path)) as s:
        h = _holes(s.model, "ht")[0]
        shape_r = s.model.world_shape(s.model.body("ht"))
        ctx.check("thread: saved and reopened keeps the modelled thread",
                  h.ThreadType == "ISOMetricProfile" and h.Threaded and h.ModelThread
                  and len(shape_r.Faces) == faces3 and abs(shape_r.Volume - vol3) < 1e-4,
                  (h.ThreadType, h.Threaded, h.ModelThread, len(shape_r.Faces), round(shape_r.Volume, 4)))

        # Undo ModelThread -> back to unmodelled tapped hole.
        s.sync(base + [op1, op2])
        st_u1 = s.status()[-1]
        h_u1 = _holes(s.model, "ht")[0]
        shape_u1 = s.model.world_shape(s.model.body("ht"))
        ctx.check("thread: undoing ModelThread restores the tapped hole",
                  st_u1["status"] == "ok" and h_u1.Threaded and not h_u1.ModelThread
                  and len(shape_u1.Faces) == faces2 and abs(shape_u1.Volume - vol2) < 1e-4,
                  (h_u1.Threaded, h_u1.ModelThread, len(shape_u1.Faces), round(shape_u1.Volume, 4)))

        # Undo all three -> back to plain unthreaded hole.
        s.sync(base)
        st_u0 = s.status()[-1]
        h_u0 = _holes(s.model, "ht")[0]
        ctx.check("thread: undoing all thread edits restores the plain hole",
                  st_u0["status"] == "ok" and h_u0.ThreadType == "None"
                  and not h_u0.Threaded and not h_u0.ModelThread,
                  (h_u0.ThreadType, h_u0.Threaded, h_u0.ModelThread))


def ctx_vec(t):
    import FreeCAD as App
    return App.Vector(*t)
