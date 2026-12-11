"""Hole (T311, H414): a `hole` op drills one FreeCAD PartDesign::Hole, on a placed point sketch, into a board's face.

A 600 x 400 x 18 plank: each wood-screw preset with an 82 degree countersink, through, removes the cylinder plus
the cone's frustum (FreeCAD's custom countersink runs from the head diameter down to the clearance hole, probes/
H414-hole-cuts); 90 degrees, a counterbore, a plain Custom hole and blind holes likewise, to 0.01 mm^3. The Hole is
the Body's Tip, labelled as a person would (`Screw hole #8`, `Hole 6 mm`), ThreadType None, ModelThread False,
custom cut values. A through hole drilled up from the bottom stays through when resize_stock thickens the board
(ThroughAll); a linked copy's hole goes into the shared definition (both copies lose it); on a wedge's 30 degree top
the hole's axis follows the face's normal; a fillet made first stays the Tip (H394). A centre off the face, an
unknown board and a counterbore narrower than its hole are refused, saying why, leaving no sketch or Hole. Saved,
reopened and rebuilt from the journal, the hole has the same volume and native properties; undone, nothing stays."""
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

    # A fillet made first stays the Tip (H394): the Hole goes in before it.
    rounded = PLANK + [{"id": "hl_f", "type": "fillet", "radius": 3,
                        "targets": [{"body": "hl", "a": [X, Y, T], "b": [X + 600, Y, T]}]}]

    def before_fillet(st, a, b):
        m = ctx.S.model
        tip = m.body("hl").Tip
        lost = a["boards"]["hl"]["vol"] - b["boards"]["hl"]["vol"] if "hl" in a["boards"] else None
        return [ok(st, 4), ("the Fillet stays the Tip, the Hole under it", tip.TypeId == "PartDesign::Fillet"
                            and any(o.TypeId == "PartDesign::Hole" for o in tip.OutListRecursive), tip.TypeId),
                ("still rounded and drilled", abs(600 * 400 * T - (9 - 9 * math.pi / 4) * 600 - removed(6, T)
                                                  - b["boards"]["hl"]["vol"]) < 0.5, (lost, b["boards"]["hl"]["vol"]))]
    ctx.step("hole: on a filleted board, the fillet stays last", FIX + rounded + [hole("hl_h", c0, 6)], before_fillet)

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


def ctx_vec(t):
    import FreeCAD as App
    return App.Vector(*t)
