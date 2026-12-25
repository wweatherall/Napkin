"""Scenario: Revolve / Sphere (H845, T605).

Every ordinary action on a sphere (move, copy, array, rotate, mirror, paint, group, hide, delete,
undo, save, reopen, linked copies, Properties diameter edit), mesh export (face/edge runs on 1 Sphere
face + degenerated pole edges), and G10 plain-words refusals on non-flat operations (hole, draw on)."""
import math
import os
import tempfile

import FreeCAD as App

from common import OpError
from export import _mesh_bytes
import object_properties
from session import Session


def _sphere_op(oid="rv1", bid="sph1", center=(0, 0, 50), diameter=100.0, **extra):
    op = {"id": oid, "type": "revolve", "kind": "sphere", "center": list(center), "diameter": diameter, "body": bid}
    op.update(extra)
    return op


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
