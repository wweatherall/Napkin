"""Scenario: Revolve / Sphere (H845, T605).

Every ordinary action on a sphere (move, copy, array, rotate, mirror, paint, group, hide, delete,
undo, save, reopen, linked copies, Properties diameter edit), mesh export (face/edge runs on 1 Sphere
face + degenerated pole edges), and G10 plain-words refusals on non-flat operations (hole, draw on)."""
import math
import os
import tempfile

import FreeCAD as App
import Part

from common import OpError
from edit_drawing import drawing_at
from export import _mesh_bytes
import object_properties
from session import Session


def _sphere_op(oid="rv1", bid="sph1", center=(0, 0, 50), diameter=100.0, **extra):
    op = {"id": oid, "type": "revolve", "kind": "sphere", "center": list(center), "diameter": diameter, "body": bid}
    op.update(extra)
    return op


def _coved_leg(length, r, half, depth):
    """A cylinder's volume less a cove: an arc `depth` deep over a chord of 2 * `half`, spun (Pappus, the slice summed)."""
    big = (half ** 2 + depth ** 2) / (2 * depth)
    n = 20000
    xs = (-half + 2 * half * (i + 0.5) / n for i in range(n))
    left = sum((r - (math.sqrt(big ** 2 - x ** 2) - (big - depth))) ** 2 for x in xs) * 2 * half / n
    return math.pi * (r ** 2 * (length - 2 * half) + left)


def run(ctx):
    check = ctx.check
    tmp = tempfile.mkdtemp(prefix="napkin-revolve-")
    model_path = os.path.join(tmp, "sphere.FCStd")
    out_dir = os.path.join(tmp, "out")
    os.makedirs(out_dir, exist_ok=True)
    s = Session(model_path, fresh=True)
    ops = []

    def sync(new_ops, label=""):
        ops.extend(new_ops)
        s.sync(ops)
        for entry in s.applied[-len(new_ops):]:
            if entry.get("status") != "ok":
                return entry
        return None

    # 1. Create sphere
    err = sync([_sphere_op("rv1", "sph1", (0, 0, 50), 100.0)])
    check("sphere: builds cleanly", err is None, err)
    b = s.model.body("sph1")
    opened = drawing_at(s.model, "sph1")
    check("a sphere opens its diameter step", (opened["step"] or {}).get("kind") == "sized", opened["reason"])
    ws = s.model.world_shape(b)
    exact_vol = (4.0 / 3.0) * math.pi * 50.0 ** 3
    check("sphere: valid solid with one Sphere face",
          ws.isValid() and len(ws.Solids) == 1 and len(ws.Faces) == 1 and ws.Faces[0].Surface.__class__.__name__ == "Sphere",
          [(f.Surface.__class__.__name__) for f in ws.Faces])
    check("sphere: exact volume", abs(ws.Volume - exact_vol) < 1e-2, (ws.Volume, exact_vol))
    bb = ws.BoundBox
    check("sphere: exact bbox",
          abs(bb.XMin + 50) < 1e-3 and abs(bb.XMax - 50) < 1e-3 and abs(bb.ZMin) < 1e-3 and abs(bb.ZMax - 100) < 1e-3,
          str(bb))

    # Mesh export handles 1 Sphere face + degenerated pole edges
    mesh = _mesh_bytes(ws, corners=True)
    check("sphere: _mesh_bytes succeeds", len(mesh) > 0, len(mesh))

    # 2. Properties: shows Sphere / Diameter and allows editing
    info = object_properties.inspect(s.model, "sph1")
    sections = info.get("summary", {}).get("values", [])
    diam_field = None
    for sec in sections:
        if sec.get("title") == "Sphere":
            for f in sec.get("fields", []):
                if f.get("key") == "shape.diameter":
                    diam_field = f
    check("sphere: Properties shows editable Diameter",
          diam_field is not None and diam_field.get("edit") is not None and abs(diam_field["value"] - 100.0) < 1e-3,
          sections)

    if diam_field is not None:
        ed = diam_field["edit"]
        err = sync([{"id": "pe1", "type": "property_edit", "body": "sph1",
                     "object": ed["object"], "property": ed["property"],
                     "value": "120mm", "mode": "value"}])
        check("sphere: editing Diameter in Properties works", err is None, err)
        ws = s.model.world_shape(s.model.body("sph1"))
        v120 = (4.0 / 3.0) * math.pi * 60.0 ** 3
        check("sphere: resized volume matches 120mm", abs(ws.Volume - v120) < 1e-1, (ws.Volume, v120))
        # Undo the diameter edit
        ops.pop()
        s.sync(ops)

    # 3. Move, Copy, Array, Rotate, Mirror, Paint, Group, Hide
    check("sphere: move", sync([{"id": "mv1", "type": "move", "targets": ["sph1"], "vector": [200, 0, 0]}]) is None)
    check("sphere: moved centre", abs(s.model.world_shape(s.model.body("sph1")).BoundBox.Center.x - 200.0) < 1e-2)

    check("sphere: linked copy", sync([{"id": "cp1", "type": "move", "targets": ["sph1"], "vector": [0, 150, 0],
                                        "copy": True, "new_ids": ["sph2"]}]) is None)
    check("sphere: array (2 more copies)", sync([{"id": "arr1", "type": "move", "targets": ["sph1"], "vector": [150, 0, 0],
                                                  "copy": True, "count": 2, "new_ids": ["sph3", "sph4"]}]) is None)
    check("sphere: rotate", sync([{"id": "rt1", "type": "rotate", "targets": ["sph1"],
                                   "centre": [200, 0, 50], "axis": [1, 0, 0], "angle": 45}]) is None)
    check("sphere: mirror", sync([{"id": "mr1", "type": "mirror", "targets": ["sph2"], "new_ids": ["sph2m"],
                                   "group": "gm1", "plane": {"point": [0, 300, 0], "normal": [0, 1, 0]}}]) is None)
    with ctx.affects("sph2", "sph3", "sph4", "sph2m"):
        check("sphere: paint", sync([{"id": "sm1", "type": "set_material", "targets": ["sph1"], "material": "white-oak"}]) is None)
    check("sphere: group", sync([{"id": "as1", "type": "make_assembly", "targets": ["sph1", "sph3"], "new_id": "a_sph"}]) is None)
    check("sphere: hide", sync([{"id": "hd1", "type": "hide", "targets": ["sph4"]}]) is None)

    # Linked copy follows a Diameter edit on the original
    info2 = object_properties.inspect(s.model, "sph1")
    df2 = next((f for sec in info2.get("summary", {}).get("values", []) for f in sec.get("fields", []) if f.get("key") == "shape.diameter"), None)
    if df2 is not None:
        ed = df2["edit"]
        with ctx.affects("sph2", "sph3", "sph4", "sph2m"):
            err = sync([{"id": "pe2", "type": "property_edit", "body": "sph1",
                         "object": ed["object"], "property": ed["property"],
                         "value": "80mm", "mode": "value"}])
        v80 = (4.0 / 3.0) * math.pi * 40.0 ** 3
        v_copy = s.model.world_shape(s.model.body("sph2")).Volume
        check("sphere: linked copy follows Diameter edit", err is None and abs(v_copy - v80) < 1e-1, (v_copy, v80))

    # Save and reopen
    s.save(out_dir)
    s2 = Session(model_path)
    s2.sync(ops)
    v_orig = s.model.world_shape(s.model.body("sph1")).Volume
    v_reopen = s2.model.world_shape(s2.model.body("sph1")).Volume
    check("sphere: save and reopen preserves volume", abs(v_reopen - v_orig) < 1e-2, (v_reopen, v_orig))

    # Delete & undo
    check("sphere: delete copy", sync([{"id": "del1", "type": "delete", "targets": ["sph4"]}]) is None)
    check("sphere: deleted copy gone", "sph4" not in s.model.bodies())
    ops.pop()
    s.sync(ops)
    check("sphere: undo delete restores copy", "sph4" in s.model.bodies())

    # 4. Non-flat refusals (G10): hole on sphere face, draw on sphere face
    bb_sph = s.model.world_shape(s.model.body("sph1")).BoundBox
    c_sph = bb_sph.Center
    sph_pt = [c_sph.x, c_sph.y, bb_sph.ZMax]
    hole_res = sync([{"id": "hl_bad", "type": "hole",
                      "face": {"body": "sph1", "normal": [0, 0, 1], "point": sph_pt},
                      "center": sph_pt, "diameter": 5.0}])
    check("sphere: hole refused in plain words with advice",
          hole_res is not None and "Subtract" in str(hole_res.get("message", "")),
          hole_res)
    ops.pop()
    s.sync(ops)

    # H855: a ball's seam and poles aren't edges. A big ball's mesh lies further inside it, so a pick does too.
    seam = [[c_sph.x + bb_sph.XLength / 2, c_sph.y, c_sph.z], [c_sph.x, c_sph.y, bb_sph.ZMax]]
    for kind, size in (("fillet", {"radius": 5}), ("chamfer", {"size": 5})):
        res = sync([{"id": "f_bad", "type": kind, "targets": [{"body": "sph1", "a": seam[0], "b": seam[1]}], **size}])
        check(f"sphere: {kind} says it has no edges", res is not None and "has no edges" in str(res.get("message", "")), res)
        ops.pop()
        s.sync(ops)
    res = sync([_sphere_op("rv_big", "big", (5000, 0, 1500), 3000.0),
                {"id": "hl_big", "type": "hole", "face": {"body": "big", "normal": [0, 0, 1], "point": [5000, 0, 2999.55]},
                 "center": [5000, 0, 2999.55], "diameter": 5.0}])
    check("3 m sphere: a pick on its coarser mesh still finds its curved face", res is not None and "curved" in str(res.get("message", "")), res)
    del ops[-2:]
    s.sync(ops)

    draw_res = sync([{"id": "r_bad", "type": "rect",
                      "plane": {"on": {"body": "sph1", "normal": [0, 0, 1], "point": sph_pt}},
                      "size": [20, 20]}])
    check("sphere: draw on sphere refused in plain words",
          draw_res is not None and "two ways" in str(draw_res.get("message", "")),
          draw_res)
    ops.pop()
    s.sync(ops)

    # 5. H848: a sphere put on a surface (`normal`) sits on it: a new diameter keeps it touching that surface,
    # on the ground and on a sloped face alike, and the FreeCAD file's Body sits where it touches.
    s3 = Session(os.path.join(tmp, "sitting.FCStd"), fresh=True)
    tilt = [0.0, -math.sqrt(0.5), math.sqrt(0.5)]
    sit = [_sphere_op("rv_s", "sit1", (0, 0, 50), 100.0, normal=[0, 0, 1]),
           _sphere_op("rv_t", "sit2", (300 + 40 * tilt[0], 40 * tilt[1], 40 * tilt[2]), 80.0, normal=tilt)]
    s3.sync(sit)
    check("sitting sphere: builds", all(a.get("status") == "ok" for a in s3.applied), s3.applied)
    ws = s3.model.world_shape(s3.model.body("sit1"))
    check("sitting sphere: same ball as before", abs(ws.BoundBox.ZMin) < 1e-6 and abs(ws.BoundBox.ZMax - 100) < 1e-6,
          str(ws.BoundBox))
    check("sitting sphere: its Body sits where it touches the ground",
          s3.model.body("sit1").Placement.Base.distanceToPoint(App.Vector(0, 0, 0)) < 1e-9,
          s3.model.body("sit1").Placement)
    for bid, low, n in (("sit1", App.Vector(0, 0, 0), App.Vector(0, 0, 1)), ("sit2", App.Vector(300, 0, 0), App.Vector(*tilt))):
        info = object_properties.inspect(s3.model, bid)
        ed = next(f["edit"] for sec in info["summary"]["values"] for f in sec["fields"] if f.get("key") == "shape.diameter")
        sit.append({"id": "pe_" + bid, "type": "property_edit", "body": bid, "object": ed["object"],
                    "property": ed["property"], "value": "40mm", "mode": "value"})
        s3.sync(sit)
        ws = s3.model.world_shape(s3.model.body(bid))
        centre = ws.Solids[0].CenterOfMass
        check(f"sitting sphere {bid}: a smaller diameter keeps it on its surface (H848)",
              abs(ws.Volume - 4 / 3 * math.pi * 20 ** 3) < 1e-2 and (centre - (low + n * 20)).Length < 1e-6,
              (centre, low + n * 20))
    check("sitting sphere: Properties calls it a Sphere",
          object_properties.inspect(s3.model, "sit1")["summary"]["context"] == "Sphere")

    # 6. H848: the spin under Revolve (H847): any closed outline, an axis in its plane, any angle, and its cut.
    s4 = Session(os.path.join(tmp, "profile.FCStd"), fresh=True)
    board = [{"id": "r_b", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [200, 100]},
             {"id": "n_b", "type": "new_board", "target": {"rect": "r_b"}, "distance": 40, "body": "brd"}]
    side = {"body": "brd", "normal": [0, -1, 0], "point": [100, 0, 20]}
    tries = [
        ("a rectangle spun a quarter turn round its own edge",
         [{"id": "r_p", "type": "rect", "plane": {"origin": [300, 0, 0], "normal": [0, 0, 1]}, "size": [50, 20]},
          {"id": "rv_p", "type": "revolve", "kind": "profile", "profile": {"rect": "r_p"}, "angle": 90, "body": "rev1",
           "axis": {"point": [300, 0, 0], "direction": [1, 0, 0]}}], math.pi * 20 ** 2 * 50 / 4),
        ("a circle spun whole round an axis beside it (a ring)",
         [{"id": "c_p", "type": "circle", "plane": {"origin": [300, 300, 0], "normal": [0, 0, 1]}, "radius": 10},
          {"id": "rv_c", "type": "revolve", "kind": "profile", "profile": {"rect": "c_p"}, "body": "rev2",
           "axis": {"point": [300, 330, 0], "direction": [1, 0, 0]}}], 2 * math.pi ** 2 * 30 * 10 ** 2),
        ("a board's flat face spun round a tilted axis in its plane",
         [{"id": "rv_f", "type": "revolve", "kind": "profile", "profile": {"face": side}, "angle": 30, "body": "rev3",
           "axis": {"point": [200, 0, 0], "direction": [0.6, 0, 0.8]}}], None),
        ("a drawing on the board's top cut into it, spun a quarter turn down round its edge",
         [{"id": "r_g", "type": "rect", "plane": {"on": {"body": "brd", "normal": [0, 0, 1], "point": [80, 40, 40]}},
           "size": [40, 20]},
          {"id": "rv_g", "type": "revolve", "kind": "profile", "profile": {"rect": "r_g"}, "cut": True, "angle": 90,
           "axis": {"point": [0, 60, 40], "direction": [1, 0, 0]}}], None),
    ]
    for name, extra, volume in tries:
        s4.sync(board + extra)
        last = s4.applied[-1]
        ok = last.get("status") == "ok"
        made = s4.model.world_shape(s4.model.body(extra[-1].get("body", "brd"))) if ok else None
        right = made is not None and made.isValid() and (volume is None or abs(made.Volume - volume) < 1e-2 * volume)
        check(f"revolve: {name}", ok and right, (last, made and made.Volume, volume))
    left = s4.model.world_shape(s4.model.body("brd")).Volume
    check("revolve cut: the board lost a quarter round 20 mm by 40 mm", abs(left - (200 * 100 * 40 - math.pi * 20 ** 2 * 40 / 4)) < 1,
          left)
    refusals = [
        ("an axis across the outline", {"profile": {"rect": "r_p2"}, "body": "rev9",
                                       "axis": {"point": [325, 0, 0], "direction": [0, 1, 0]}}, "crosses"),
        ("an axis out of the outline's plane", {"profile": {"rect": "r_p2"}, "body": "rev9",
                                               "axis": {"point": [300, 0, 0], "direction": [0, 0, 1]}}, "plane"),
        ("a cut with a loose drawing", {"profile": {"rect": "r_p2"}, "cut": True,
                                       "axis": {"point": [300, 0, 0], "direction": [1, 0, 0]}}, "board"),
    ]
    for name, fields, word in refusals:
        s4.sync(board + [{"id": "r_p2", "type": "rect", "plane": {"origin": [300, 0, 0], "normal": [0, 0, 1]},
                          "size": [50, 20]}, dict({"id": "rv_x", "type": "revolve", "kind": "profile"}, **fields)])
        last = s4.applied[-1]
        check(f"revolve refused, saying why: {name}", last.get("status") != "ok" and word in last.get("message", ""), last)
    s4.sync(board)

    # 7. H848: Push/Pull on a ball says it's curved, not that no face faces that way.
    s3.sync(sit[:1])
    s3.sync(sit[:1] + [{"id": "pp_ball", "type": "push_pull", "distance": 10,
                        "target": {"face": {"body": "sit1", "normal": [0.6, 0, 0.8], "point": [29.97, 0, 89.96]}}}])
    check("push/pull on a ball: refused because it's curved",
          s3.applied[-1].get("status") != "ok" and "curved" in s3.applied[-1].get("message", ""), s3.applied[-1])
    s3.sync(sit[:1])

    # 8. H848: the plans' part frame sizes a ball by its shape (it was 0 x 0 x 50: a ball has only its two poles as
    # corners), and Solid Tools take a ball as a cutter.
    from export import _board_local_shape
    _, L, W, T = _board_local_shape(s3.model.world_shape(s3.model.body("sit1")))
    check("cut list: a 100 mm ball is 100 x 100 x 100", max(abs(L - 100), abs(W - 100), abs(T - 100)) < 1e-3, (L, W, T))
    s4.sync(board + [_sphere_op("rv_cut", "ball", (100, 50, 40), 40.0),
                     {"id": "sb_cut", "type": "solid", "kind": "subtract", "targets": ["ball", "brd"]}])
    kept = [b for b in ("brd", "ball") if b in s4.model.bodies()]
    left = s4.model.world_shape(s4.model.body(kept[0])).Volume if kept else 0.0
    check("Subtract: a ball centred on the top leaves a half-ball hollow",
          s4.applied[-1].get("status") == "ok" and abs(left - (200 * 100 * 40 - 2 / 3 * math.pi * 20 ** 3)) < 1, left)
    s4.sync(board)

    # 9. H847: whole drawings split along the centre line. Each: (name, ops, volumes of the boards it makes).
    def rect(oid, origin, size, normal=(0, 0, 1)):
        return {"id": oid, "type": "rect", "plane": {"origin": list(origin), "normal": list(normal)}, "size": list(size)}

    def circle(oid, centre, radius, normal=(0, 0, 1)):
        return {"id": oid, "type": "circle", "plane": {"origin": list(centre), "normal": list(normal)}, "radius": radius}

    def line(oid, a, b, normal=(0, 0, 1)):
        return {"id": oid, "type": "line", "plane": {"origin": list(a), "normal": list(normal)}, "end": list(b)}

    def spin(drawing, areas, at, along, normal=(0, 0, 1), close=None, **fields):
        profile = {"drawing": drawing, "normal": list(normal), "areas": [list(a) for a in areas]}
        if close:
            profile["close"] = close
        return dict({"id": "rv", "type": "revolve", "kind": "profile", "profile": profile,
                     "axis": {"point": list(at), "direction": list(along)}}, **fields)

    def volumes(sess):
        return {bid: sess.model.world_shape(o).Volume for bid, o in sess.model.bodies().items()}

    X, Y, Z, F = (1, 0, 0), (0, 1, 0), (0, 0, 1), (0, -1, 0)
    pi = math.pi
    s5 = Session(os.path.join(tmp, "split.FCStd"), fresh=True)
    drawn = [
        ("a rectangle split down its middle, one side picked",
         [rect("r", (0, 0, 0), (50, 40)), spin(["r"], [(20, 30, 0)], (0, 20, 0), X, body="n1")], {"n1": pi * 20 ** 2 * 50}),
        ("a centre line along an edge sent in single precision (304.79998779)",
         [rect("r", (304.8, 0, 0), (50, 40)), spin(["r"], [(320, 30, 0)], (304.79998779, 0, 0), Y, body="n1")],
         {"n1": pi * 50 ** 2 * 40}),
        ("three lines the centre line closes",
         [line("a", (0, 0, 0), (0, 30, 0)), line("b", (0, 30, 0), (50, 30, 0)), line("c", (50, 30, 0), (50, 0, 0)),
          spin(["a", "b", "c"], [(20, 10, 0)], (10, 0, 0), X, body="n1")], {"n1": pi * 30 ** 2 * 50}),
        ("one sloped line, closed square to the centre line at both ends",
         [line("b", (0, 30, 0), (50, 40, 0)),
          spin(["b"], [(20, 10, 0)], (10, 0, 0), X, body="n1", close=[[[0, 30, 0], [0, 0, 0]], [[50, 40, 0], [50, 0, 0]]])],
         {"n1": pi * 50 * (30 ** 2 + 30 * 40 + 40 ** 2) / 3}),
        ("a circle split through its centre (a ball)",
         [circle("c", (0, 0, 0), 20), spin(["c"], [(0, 10, 0)], (0, 0, 0), X, body="n1")], {"n1": 4 / 3 * pi * 20 ** 3}),
        ("a half ring", [circle("c", (0, 0, 0), 10), spin(["c"], [(0, 0, 0)], (0, 40, 0), X, body="n1", angle=180)],
         {"n1": pi ** 2 * 40 * 10 ** 2}),
        ("two areas apart: a board each", [rect("r", (0, 0, 0), (20, 10)), rect("q", (30, 0, 0), (20, 10)),
         spin(["r", "q"], [(10, 5, 0), (40, 5, 0)], (10, 0, 0), X, body="n1", new_ids=["n2"])],
         {"n1": pi * 100 * 20, "n2": pi * 100 * 20}),
        ("a line that ends inside the area bounds nothing", [rect("r", (0, 0, 0), (50, 40)), line("t", (20, 40, 0), (20, 25, 0)),
         spin(["r", "t"], [(40, 35, 0)], (0, 0, 0), X, body="n1")], {"n1": pi * 40 ** 2 * 50}),
        ("an area inside another taken out leaves a hollow", [rect("r", (0, 0, 0), (50, 40)), circle("c", (25, 20, 0), 5),
         spin(["r", "c"], [(5, 35, 0)], (0, 0, 0), X, body="n1")], {"n1": pi * 40 ** 2 * 50 - 2 * pi ** 2 * 20 * 25}),
        ("an area inside another, both picked, is one board", [rect("r", (0, 0, 0), (50, 40)), circle("c", (25, 20, 0), 5),
         spin(["r", "c"], [(5, 35, 0), (25, 20, 0)], (0, 0, 0), X, body="n1")], {"n1": pi * 40 ** 2 * 50}),
        ("a drawing on a sloped plane", [rect("r", (0, 0, 0), (50, 40), (0, -0.6, 0.8)),
         spin(["r"], [(25, 16, 12)], (0, 0, 0), X, (0, -0.6, 0.8), body="n1")], {"n1": pi * 40 ** 2 * 50}),
    ]
    # H874: a stool's leg as the window recorded it: lines in single precision, arcs rounded, one line drawn backwards.
    leg = [(457.20001220703125, -25.399999618530273, 0), (863.5999755859375, -25.399999618530273, 0), (863.5999755859375, -15.875, 0),
           (749.2999877929688, -15.875, 0)]
    drawn.append(("lines and an arc that meet a hair apart, one line the other way round",
                  [line("end", leg[0], (457.20001220703125, -15.875, 0)), *(line(f"l{i}", a, b) for i, (a, b) in enumerate(zip(leg, leg[1:]))),
                   {"id": "cove", "type": "arc", "plane": {"origin": [749.3, -15.875, 0], "normal": list(Z)}, "mid": [739.775, -20.6375, 0],
                    "end": [730.25, -15.875, 0]},
                   line("rest", (730.2500366210938, -15.875, 0), (457.20001220703125, -15.875, 0)),
                   spin(["end", "l0", "l1", "l2", "cove", "rest"], [(600, -20, 0)], leg[0], X, body="n1")],
                  {"n1": _coved_leg(406.4, 9.525, 9.525, 4.7625)}))
    for size in (0.2, 5000):
        drawn.append((f"{size} mm cylinder", [rect("r", (0, 0, 0), (size, size)),
                      spin(["r"], [(size / 2, size / 2, 0)], (0, 0, 0), X, body="n1")], {"n1": pi * size ** 3}))
    for name, steps, want in drawn:
        s5.sync(steps)
        got = volumes(s5)
        gone = not [o for o in s5.model.doc.Objects if getattr(o, "SSLineId", "")
                    or getattr(o, "RectId", "") and o.getParentGeoFeatureGroup() is None]
        check(f"revolve a drawing: {name}", s5.applied[-1].get("status") == "ok" and got.keys() == want.keys()
              and all(abs(got[b] - v) < 1e-5 * v for b, v in want.items()), (s5.applied[-1], got, want))
        check(f"revolve a drawing: used up ({name})", gone)
        for bid in got:
            opened = drawing_at(s5.model, bid, name=s5.model.body(bid).Tip.Name)
            check(f"open the spun outline again ({name}, {bid})", bool((opened["drawing"] or {}).get("spin")), opened["reason"])
    for name, steps, word in (
            ("both sides of the centre line", [rect("r", (0, 0, 0), (50, 40)),
             spin(["r"], [(20, 30, 0), (20, 10, 0)], (0, 20, 0), X, body="n1")], "side"),
            ("an area that isn't closed", [line("a", (0, 0, 0), (0, 30, 0)), spin(["a"], [(20, 10, 0)], (0, 0, 0), X, body="n1")],
             "closed"),
            ("a drawing deleted first", [rect("r", (0, 0, 0), (50, 40)), {"id": "d", "type": "delete", "targets": ["r"]},
             spin(["r"], [(20, 30, 0)], (0, 0, 0), X, body="n1")], "gone")):
        s5.sync(steps)
        check(f"revolve a drawing refused, saying why: {name}",
              s5.applied[-1].get("status") != "ok" and word in s5.applied[-1].get("message", ""), s5.applied[-1])

    # 10. H847, item 7: the outline lives on in the board: its angle in Properties, its sketch in FreeCAD.
    s5.sync([])
    whole = [rect("r", (0, 0, 0), (50, 40)), spin(["r"], [(20, 30, 0)], (0, 0, 0), X, body="n1")]
    s5.sync(whole)
    field = next(f for f in object_properties.inspect(s5.model, "n1")["summary"]["values"][0]["fields"]
                 if f["label"] == "Angle")
    s5.sync(whole + [{"id": "pe", "type": "property_edit", "body": "n1", "object": field["edit"]["object"],
                       "property": field["edit"]["property"], "value": "90", "mode": "value"}])
    check("revolve: a typed angle in Properties turns it a quarter",
          s5.applied[-1].get("status") == "ok" and abs(volumes(s5)["n1"] - pi * 1600 * 50 / 4) < 1, (field, volumes(s5)))
    body = s5.model.body("n1")
    sketch = body.Tip.Profile[0]
    sketch.setDatum("Width", App.Units.Quantity("30 mm"))       # the far side of the drawing was 40 mm out
    s5.model.doc.recompute()
    check("revolve: the drawing edited in FreeCAD changes the solid", abs(volumes(s5)["n1"] - pi * 900 * 50 / 4) < 1,
          volumes(s5))

    # 11. H847, item 6: joined to a board or cut out of it: any board, under its roundings, on every copy or one alone.
    s6 = Session(os.path.join(tmp, "into.FCStd"), fresh=True)
    block = [rect("r_a", (0, 0, 0), (100, 100)),
             {"id": "n_a", "type": "new_board", "target": {"rect": "r_a"}, "distance": 40, "body": "a"}]
    bowl = [circle("c", (50, 50, 40), 30, F), spin(["c"], [(60, 50, 30)], (50, 50, 0), Z, F, into="a", cut=True)]
    solid = 100 * 100 * 40.0
    s6.sync(block + bowl)
    check("revolve cut: a bowl hollowed from a square block by a drawing that isn't on its face",
          s6.applied[-1].get("status") == "ok" and abs(volumes(s6)["a"] - (solid - 2 / 3 * pi * 30 ** 3)) < 1, volumes(s6))
    fields = [(sec["title"], f["key"], f["value"]) for sec in object_properties.inspect(s6.model, "a")["summary"]["values"]
              for f in sec["fields"]]
    check("revolve cut: Properties shows its angle, the board still its own sizes",
          ("Revolve cut", "feature1.angle", 360.0) in fields and any(k == "pull.length" for _, k, _ in fields), fields)
    s6.sync(block + [{"id": "f", "type": "fillet", "targets": [{"body": "a", "a": [0, 0, 40], "b": [100, 0, 40]}], "radius": 5},
                     circle("c", (50, 0, 40), 8, F), spin(["c"], [(53, 0, 40)], (50, 0, 0), Z, F, into="a", cut=True)])
    kinds = [f.TypeId.split("::")[1] for f in s6.model.body("a").Group if f.isDerivedFrom("PartDesign::Feature")]
    check("revolve cut: goes in under the board's rounding (I110)",
          s6.applied[-1].get("status") == "ok" and s6.model.body("a").Tip.TypeId == "PartDesign::Fillet"
          and "Groove" in kinds and s6.model.body("a").Tip.BaseFeature.TypeId == "PartDesign::Groove", (kinds, s6.applied[-1]))
    for name, extra, word in (
            ("a cut that misses", [rect("r", (300, 0, 0), (50, 40)), spin(["r"], [(320, 30, 0)], (300, 0, 0), X, into="a", cut=True)],
             "remove nothing"),
            ("a cut that takes everything", [rect("r", (-500, 50, 0), (1000, 500)),
             spin(["r"], [(0, 200, 0)], (0, 50, 0), X, into="a", cut=True)], "all of"),
            ("a cut right across", [rect("r", (45, -200, 20), (10, 500)),
             spin(["r"], [(50, 200, 20)], (45, 50, 20), X, into="a", cut=True)], "2 pieces"),
            ("a join that doesn't touch", [rect("r", (110, 50, 20), (30, 15)),
             spin(["r"], [(120, 60, 20)], (110, 50, 20), X, into="a")], "touch")):
        s6.sync(block + extra)
        check(f"revolve into a board refused, saying why: {name}",
              s6.applied[-1].get("status") != "ok" and word in s6.applied[-1].get("message", ""), s6.applied[-1])

    copy = {"id": "cp", "type": "move", "targets": ["a"], "vector": [150, 0, 0], "copy": True}
    pair = [rect("r_p", (0, 110, 0), (100, 30)),
            {"id": "n_p", "type": "new_board", "target": {"rect": "r_p"}, "distance": 40, "body": "p"},
            {"id": "ga", "type": "make_assembly", "targets": ["a", "p"], "new_id": "g1"},
            {"id": "cp", "type": "move", "targets": ["a", "p"], "vector": [150, 0, 0], "copy": True, "count": 2,
             "new_ids": ["b", "pb", "c", "pc"], "groups": {"g1": ["g2", "g3"]}}]
    families = {
        "a row": ([dict(copy, count=2, new_ids=["b", "c"])], ("a", "b", "c")),
        "a mirrored pair": ([{"id": "cp", "type": "mirror", "targets": ["a"], "new_ids": ["b"], "group": "g",
                              "plane": {"point": [125, 0, 0], "normal": [1, 0, 0]}}], ("a", "b")),
        "a row of groups": (pair, None),
        "linked copies": ([dict(copy, new_ids=["b"])], ("a", "b")),
    }
    # A quarter turn, so a mirrored copy that turned the wrong way shows: `z` is the same quarter as a board.
    quarter = [rect("q", (200, 50, 30), (10, 10), F), spin(["q"], [(204, 50, 35)], (200, 50, 0), Z, F, angle=90)]
    ghost = Session(os.path.join(tmp, "quarter.FCStd"), fresh=True)
    ghost.sync([quarter[0], dict(quarter[1], body="z")])
    wedge = ghost.model.world_shape(ghost.model.body("z")).copy()
    check("revolve: a quarter turns counter-clockwise looking down the axis", wedge.isInside(App.Vector(203, 53, 35), 1e-3, True)
          and abs(wedge.Volume - pi * 1000 / 4) < 1e-3, wedge.Volume)
    for family, (steps, every) in families.items():
        for cut in (True, False):
            for alone in (False, True) if family != "linked copies" else (False,):
                into = [quarter[0], dict(quarter[1], into="b", cut=cut, **({"outside": True} if alone else {}))]
                if not cut:                           # joined: the same quarter, standing on the top
                    into[0] = rect("q", (200, 50, 40), (10, 10), F)
                    into[1]["profile"] = dict(into[1]["profile"], areas=[[204, 50, 45]])
                with ctx.affects("a", "b", "c", "p", "pb", "pc"):
                    s6.sync(block + steps + into)
                    after = volumes(s6)
                    wide = {bid for bid, v in after.items() if abs(v - (solid + (-1 if cut else 1) * wedge.Volume)) < 1e-2}
                    # in a row of groups the copies' IDs are dealt by group, so count them: one, or one in each of 3
                    right = wide == {"b"} if alone else wide == set(every) if every else len(wide) == 3 and "b" in wide
                    there = wedge.copy()
                    there.translate(App.Vector(0, 0, 0 if cut else 10))
                    shared = s6.model.world_shape(s6.model.body("b")).common(there).Volume
                    check(f"revolve {'cut' if cut else 'joined'} in {family}, {'one copy alone' if alone else 'every copy'}, "
                          "turned the way it was drawn", s6.applied[-1].get("status") == "ok" and right
                          and abs(shared - (0 if cut else wedge.Volume)) < 1e-2, (s6.applied[-1], after, shared))
                    feature = next(f for f in s6.doc.Objects if getattr(f, "SSOp", "") == "rv"
                                   and f.TypeId in ("PartDesign::Revolution", "PartDesign::Groove", "Part::Cut", "Part::Fuse"))
                    opened = drawing_at(s6.model, "b", name=feature.Name)
                    if feature.TypeId.startswith("PartDesign::"):
                        check(f"open the quarter {'cut' if cut else 'joined'} in {family}, one copy={alone}",
                              (opened["drawing"] or {}).get("spin", {}).get("angle") == 90, opened["reason"])
                    else:
                        check(f"the separate cut or join in {family} explains why it can't open",
                              opened["drawing"] is None and "copy" in opened["reason"], opened["reason"])
                    if alone:                       # the copy leaves: its own spin goes with it
                        s6.sync(block + steps + into + [{"id": "u", "type": "make_unique", "targets": ["b"]}])
                        shared = s6.model.world_shape(s6.model.body("b")).common(there).Volume
                        check(f"revolve {'cut' if cut else 'joined'} on one copy in {family} stays on it when it's made unique",
                              s6.applied[-1].get("status") == "ok" and abs(shared - (0 if cut else wedge.Volume)) < 1e-2,
                              (s6.applied[-1], volumes(s6), shared))
    s6.sync(block)

    # 12. A cove or a bead round a leg with a curved outline: two solids turned about one axis, where FreeCAD's boolean
    # now and then does nothing and says it's valid (probes/H847-turned-seams). Right sizes come from the flat outlines.
    x_axis = {"point": [0, 0, 0], "direction": [1, 0, 0]}
    leg = [{"id": "lc", "type": "curve", "plane": {"origin": [-70, 20, 0], "normal": [0, 0, 1]},
            "poles": [[-70, 20, 0], [-20, 45, 0], [40, 36, 0], [150, 22, 0]]},
           {"id": "lv", "type": "revolve", "kind": "profile", "axis": x_axis, "body": "leg", "profile": {
               "drawing": ["lc"], "normal": [0, 0, 1], "areas": [[0, 5, 0]],
               "close": [[[-70, 20, 0], [-70, 0, 0]], [[150, 22, 0], [150, 0, 0]]]}}]
    spline = Part.BSplineCurve()
    spline.buildFromPoles([App.Vector(*p) for p in leg[0]["poles"]], False, 3)
    corners = [App.Vector(*p) for p in ((150, 22, 0), (150, 0, 0), (-70, 0, 0), (-70, 20, 0))]
    outline = Part.Face(Part.Wire([spline.toShape(), *(Part.makeLine(a, b) for a, b in zip(corners, corners[1:]))]))

    def turned(face):
        return sum(f.Area * 2 * math.pi * f.CenterOfMass.y for f in face.Faces)

    s7 = Session(os.path.join(tmp, "coves.FCStd"), fresh=True)
    for y, r in ((38, 13), (40, 12), (36, 8), (30, 5), (42, 15)):
        bead = Part.Face(Part.Wire(Part.makeCircle(r, App.Vector(70, y, 0), App.Vector(0, 0, 1))))
        inside = turned(outline.common(bead))
        for cut in (True, False):
            ops = leg + [{"id": "cc", "type": "circle", "plane": {"origin": [70, y, 0], "normal": [0, 0, 1]}, "radius": r},
                         {"id": "cv", "type": "revolve", "kind": "profile", "axis": x_axis, "into": "leg", "cut": cut,
                          "profile": {"drawing": ["cc"], "normal": [0, 0, 1], "areas": [[70, y, 0]]}}]
            with ctx.affects("leg"):
                s7.sync(ops[:2])
            whole = s7.model.world_shape(s7.model.body("leg")).Volume
            with ctx.affects("leg"):
                s7.sync(ops)
            change = s7.model.world_shape(s7.model.body("leg")).Volume - whole
            wanted = -inside if cut else turned(bead) - inside
            check(f"a {'cove cut' if cut else 'bead'} round a curved leg, {r} mm at {y}",
                  s7.applied[-1].get("status") == "ok" and abs(change / wanted - 1) < 4e-3, (s7.applied[-1], change, wanted))
    groove = next(f for f in s7.model.body("leg").Group if f.isDerivedFrom("PartDesign::Feature") and f.BaseFeature)
    for angle in (120, 360):                        # through Properties, there and back
        ops.append({"id": f"an{angle}", "type": "property_edit", "body": "leg", "object": groove.Name, "property": "Angle",
                    "value": str(angle), "mode": "value"})
        s7.sync(ops)
        change = s7.model.world_shape(s7.model.body("leg")).Volume - whole
        check(f"its angle edited to {angle} is right too", s7.applied[-1].get("status") == "ok"
              and abs(change / (wanted * angle / 360) - 1) < 4e-3, (s7.applied[-1], change, wanted * angle / 360))
    # the leg and the cove's own size change, and FreeCAD's seams come together: it's still cut right
    ops = leg + [{"id": "cc", "type": "circle", "plane": {"origin": [70, 36, 0], "normal": [0, 0, 1]}, "radius": 9},
                 {"id": "cv", "type": "revolve", "kind": "profile", "axis": x_axis, "into": "leg", "cut": True,
                  "profile": {"drawing": ["cc"], "normal": [0, 0, 1], "areas": [[70, 36, 0]]}}]
    s7.sync([])
    s7.sync(ops)
    groove = next(f for f in s7.model.body("leg").Group if f.TypeId == "PartDesign::Groove")
    check("a spun circle keeps its radius in Properties", "Constraints.Radius" in str(
        object_properties.inspect(s7.model, "leg")["summary"]["values"]))
    for r in (13, 12, 8, 6, 9):
        ops.append({"id": f"rr{r}", "type": "property_edit", "body": "leg", "object": groove.Profile[0].Name,
                    "property": "Constraints.Radius", "value": str(r), "mode": "value"})
        s7.sync(ops)
        cove = whole - s7.model.world_shape(s7.model.body("leg")).Volume
        bead = Part.Face(Part.Wire(Part.makeCircle(r, App.Vector(70, 36, 0), App.Vector(0, 0, 1))))
        check(f"a cove's radius typed as {r} is cut right", s7.applied[-1].get("status") == "ok"
              and abs(cove / turned(outline.common(bead)) - 1) < 4e-3, (s7.applied[-1], cove))
    before = volumes(s7)
    s7.sync(ops + [dict(ops[-1], id="miss", value="1")])
    check("a typed radius that misses refuses the edit and keeps the cove", s7.applied[-1].get("status") != "ok"
          and "miss" in s7.applied[-1].get("message", "") and abs(volumes(s7)["leg"] - before["leg"]) < .01, s7.applied[-1])
    ring = [{"id": "rr", "type": "rect", "plane": {"origin": [0, 30, 0], "normal": [0, 0, 1]}, "size": [40, 20]},
            {"id": "rv", "type": "revolve", "kind": "profile", "axis": x_axis, "body": "leg",
             "profile": {"drawing": ["rr"], "normal": [0, 0, 1], "areas": [[10, 40, 0]]}}]
    s7.sync([])
    s7.sync(ring)
    sketch = s7.model.body("leg").Tip.Profile[0]
    for name, value, size in (("Length", 60, (60, 20)), ("Width", 30, (60, 30))):
        ring.append({"id": f"rs{name}", "type": "property_edit", "body": "leg", "object": sketch.Name,
                     "property": f"Constraints.{name}", "value": str(value), "mode": "value"})
        s7.sync(ring)
        volume, right = s7.model.world_shape(s7.model.body("leg")).Volume, math.pi * ((30 + size[1]) ** 2 - 900) * size[0]
        check(f"a spun rectangle's {name.lower()} typed in Properties", s7.applied[-1].get("status") == "ok"
              and abs(volume - right) < 1e-2, (s7.applied[-1], volume, right))
    # the same on one copy in a row of groups, where the cut is a Part::Cut on the row
    s7.sync([])
    row = leg + [{"id": "sr", "type": "rect", "plane": {"origin": [-70, -100, 0], "normal": [0, 0, 1]}, "size": [220, 20]},
                 {"id": "sn", "type": "new_board", "target": {"rect": "sr"}, "distance": 10, "body": "rail"},
                 {"id": "sg", "type": "make_assembly", "targets": ["leg", "rail"], "new_id": "gl"},
                 {"id": "sm", "type": "move", "targets": ["leg", "rail"], "vector": [0, 300, 0], "copy": True, "count": 2,
                  "new_ids": ["leg2", "rail2", "leg3", "rail3"], "groups": {"gl": ["gl2", "gl3"]}}]
    s7.sync(row)
    ok = all(a.get("status") == "ok" for a in s7.applied)
    whole = s7.model.world_shape(s7.model.body("leg")).Volume
    for y, r in ((38, 13), (30, 5)):
        bead = Part.Face(Part.Wire(Part.makeCircle(r, App.Vector(70, y, 0), App.Vector(0, 0, 1))))
        with ctx.affects("leg", "leg2", "leg3"):
            one = row + [{"id": "cc", "type": "circle", "plane": {"origin": [70, y, 0], "normal": [0, 0, 1]}, "radius": r},
                         {"id": "cv", "type": "revolve", "kind": "profile", "axis": x_axis, "into": "leg", "cut": True, "outside": True,
                          "profile": {"drawing": ["cc"], "normal": [0, 0, 1], "areas": [[70, y, 0]]}}]
            s7.sync(one)
        cove = whole - s7.model.world_shape(s7.model.body("leg")).Volume
        other = whole - s7.model.world_shape(s7.model.body("leg2")).Volume
        check(f"a cove round one copy's leg, {r} mm at {y}", ok and s7.applied[-1].get("status") == "ok" and abs(other) < 1e-2
              and abs(cove / turned(outline.common(bead)) - 1) < 4e-3, (s7.applied[-4:], cove, other))

    fields = object_properties.inspect(s7.model, "leg")["summary"]["values"]
    dims = {f["label"]: f for f in fields[0]["fields"]}
    check("the curved leg shows its length and outer radius from the outline", abs(dims.get("Length", {}).get("value", 0) - 220) < .01
          and abs(dims.get("Outer radius", {}).get("value", 0) - outline.optimalBoundingBox(False, False).YMax) < .01, dims)
    radius = next((f["edit"] for section in fields for f in section["fields"] if f["label"] == "Radius"), None)
    check("a one-copy cove offers its radius", bool(radius), [section["fields"] for section in fields])
    if radius:
        resize = dict(id="one", type="property_edit", body="leg", object=radius["object"], property=radius["property"],
                      expected=radius["expected"], value="8", mode="value")
        others = volumes(s7)
        others.pop("leg")
        s7.sync(one + [resize])
        bead = Part.Face(Part.Wire(Part.makeCircle(8, App.Vector(70, 30, 0), App.Vector(0, 0, 1))))
        after = volumes(s7)
        check("a typed radius changes only the picked leg", s7.applied[-1].get("status") == "ok"
              and abs((whole - after["leg"]) / turned(outline.common(bead)) - 1) < .004
              and all(abs(after[bid] - v) < .01 for bid, v in others.items()), (s7.applied[-1], after))
        s7.sync(one)
        check("undo restores the first cove", abs(whole - volumes(s7)["leg"] - cove) < .01)
        s7.sync(one + [resize])
        check("redo restores the typed cove", abs(volumes(s7)["leg"] - after["leg"]) < .01)
        s7.save(out_dir)
        reopened = Session(os.path.join(tmp, "coves.FCStd"))
        check("one-copy cove reopens at its edited size", abs(volumes(reopened)["leg"] - after["leg"]) < .01
              and "Constraints.Radius" in str(object_properties.inspect(reopened.model, "leg")["summary"]["values"]))
    s7.sync([])
    additions = [ring[0], dict(ring[1], body="turned", assembly="gl"), _sphere_op(assembly="gl"),
                 rect("low", (0, 60, 0), (20, 20)), rect("high", (0, 60, 30), (10, 10)),
                 {"id": "lf", "type": "loft", "sections": [{"rect": "low"}, {"rect": "high"}],
                  "body": "taper", "assembly": "gl"}]
    s7.sync(row[:-1] + additions)
    for bid in ("turned", "sph1", "taper"):
        board = s7.model.bodies().get(bid)
        check(f"{bid} joins the entered group", board is not None and s7.model.assembly_of(board) == s7.model.assemblies()["gl"],
              s7.applied[-6:])
    s7.sync([])
    cylinder = [rect("rim", (0, 0, 0), (140, 30)), spin(["rim"], [(60, 15, 0)], (0, 0, 0), X, body="leg")]
    coves = cylinder + row[2:] + [circle("arc", (70, 32, 0), 5),
                                  spin(["arc"], [(70, 32, 0)], (0, 0, 0), X, id="groove", into="leg", cut=True, outside=True)]
    s7.sync(coves)
    before = volumes(s7)
    sk = next(f.Profile[0] for f in s7.model.doc.Objects if f.TypeId == "PartDesign::Revolution")
    edit = {"id": "resizeleg", "type": "property_edit", "body": "leg", "object": sk.Name,
            "property": "Constraints.Width", "mode": "value", "value": "25"}
    with ctx.affects(*before):
        s7.sync(coves + [dict(edit, value="29")])
    check("a narrower leg still has its one-copy cove", s7.applied[-1].get("status") == "ok"
          and 0 < pi * 29**2 * 140 - volumes(s7)["leg"] < pi * 30**2 * 140 - before["leg"], s7.applied[-1])
    with ctx.affects(*before):
        s7.sync(coves)
        s7.sync(coves + [edit])
    check("resizing a leg past its one-copy cove refuses and keeps both", s7.applied[-1].get("status") != "ok"
          and "miss" in s7.applied[-1].get("message", "") and abs(volumes(s7)["leg"] - before["leg"]) < .01, s7.applied[-1])

    # A ball whose pole is beside a curved face of the board it cuts (H871): FreeCAD's boolean finds nothing there.
    s8 = Session(os.path.join(tmp, "ball.FCStd"), fresh=True)
    from boolean_check import ball_tilt, is_ball_step
    from test_load import ball_on, bitten, half_turned_board
    base = half_turned_board()
    for r, where, pole in ((100, "in", (754.97, -289.64, -45.23)), (100, "out of", (645.69, -381.52, -159.2)),
                           (6000, "in", (374.7, -161.52, -231.15)), (6000, "out of", (645.69, -381.52, -159.2))):
        s8.sync(base)
        whole, want = volumes(s8)["b"], bitten(s8, pole, r)
        both = base + [ball_on(pole, r)]
        for kind in ("subtract", "union"):
            s8.sync(both)
            shapes = {b: s8.model.world_shape(o) for b, o in s8.model.bodies().items()}
            skin = sum(x.Area for x in shapes.values())
            side = Part.makeSphere(r, App.Vector(pole[0], pole[1], pole[2] + r), App.Vector(1, 0, 0))
            s8.sync(both + [dict(id="join", type="solid", kind=kind, targets=["ball", "b"])])
            left = s8.model.world_shape(s8.model.body("b" if kind == "subtract" else "ball"))
            right = abs(whole - left.Volume - want) < .01 * want if kind == "subtract" else \
                abs(skin - side.common(shapes["b"]).Area - left.Area) < 1e-3 * shapes["b"].Area
            check(f"{kind} of a ball of {r}, its pole {where} the board", s8.applied[-1].get("status") == "ok" and right
                  and len(left.Solids) == 1, (s8.applied[-1], whole - left.Volume, want))
    pole = (754.97, -289.64, -45.23)
    cut = base + [ball_on(pole, 100), dict(id="cut", type="solid", kind="trim", targets=["ball", "b"], cutters=1)]
    s8.sync(cut)
    tilt = lambda s: next(ball_tilt(o) for o in s.doc.Objects if is_ball_step(o))
    foot = lambda s: (lambda b: (round(b.ZMin, 3), round(b.ZLength, 3)))(s.model.world_shape(s.model.body("ball")).BoundBox)
    check("the ball's half circle leans, out of the cut's way", tilt(s8) != 0 and foot(s8) == (pole[2], 200), (tilt(s8), foot(s8)))
    sizes = object_properties.inspect(s8.model, "ball")["summary"]["values"]
    edit = next(f["edit"] for section in sizes for f in section["fields"] if f["key"] == "shape.diameter")
    with ctx.affects("b"):                      # the trim follows its cutter
        s8.sync(cut + [dict(id="dia", type="property_edit", body="ball", object=edit["object"], property=edit["property"], value="300", mode="value")])
    check("a leaning ball takes a new diameter and keeps its foot", s8.applied[-1].get("status") == "ok" and foot(s8) == (pole[2], 300), foot(s8))
    with ctx.affects("b"):
        s8.sync(cut + [dict(id="big", type="scale", targets=["ball"], anchor=list(pole), factors=[2, 2, 2])])
    check("a leaning ball scales", s8.applied[-1].get("status") == "ok" and foot(s8) == (pole[2], 400), (s8.applied[-1], foot(s8)))
    s8.sync(cut[:-1])
    check("undo stands it up again", tilt(s8) == 0, tilt(s8))
    s8.sync(cut)
    s8.save(out_dir)
    reopened = Session(os.path.join(tmp, "ball.FCStd"))
    for o in reopened.doc.Objects:
        o.touch()
    reopened.doc.recompute()
    check("a leaning ball and its cut reopen", tilt(reopened) == tilt(s8) and all(
        abs(v - volumes(s8)[b]) < .01 for b, v in volumes(reopened).items()), (volumes(reopened), volumes(s8)))
    apart = (5000, 5000, 3000)
    s8.sync(base + [ball_on(apart, 100), dict(id="join", type="solid", kind="subtract", targets=["ball", "b"])])
    check("a ball beside the board is told it doesn't overlap", "doesn't overlap" in str(s8.applied[-1].get("message")), s8.applied[-1])
    boards = [op for i, at in enumerate(((0, 0), (50, 0), (0, 60))) for op in (
        rect(f"q{i}", (*at, 0), (100, 100)), dict(id=f"p{i}", type="new_board", target=dict(rect=f"q{i}"), distance=20, body=f"o{i}"))]
    s8.sync(boards + [dict(id="join", type="solid", kind="intersect", targets=["o0", "o1", "o2"])])
    check("three boards that share room aren't told they don't", s8.applied[-1].get("status") == "ok"
          or "two at a time" in s8.applied[-1].get("message", ""), s8.applied[-1])
