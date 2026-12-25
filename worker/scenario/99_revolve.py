"""Scenario: Revolve / Sphere (H845, T605).

Every ordinary action on a sphere (move, copy, array, rotate, mirror, paint, group, hide, delete,
undo, save, reopen, linked copies, Properties diameter edit), mesh export (face/edge runs on 1 Sphere
face + degenerated pole edges), and G10 plain-words refusals on non-flat operations (hole, draw on)."""
import math
import os
import tempfile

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

    draw_res = sync([{"id": "r_bad", "type": "rect",
                      "plane": {"on": {"body": "sph1", "normal": [0, 0, 1], "point": sph_pt}},
                      "size": [20, 20]}])
    check("sphere: draw on sphere refused in plain words",
          draw_res is not None and "two ways" in str(draw_res.get("message", "")),
          draw_res)
    ops.pop()
    s.sync(ops)
