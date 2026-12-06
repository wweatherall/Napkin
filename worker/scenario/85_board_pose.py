"""A47 step 1 (H273): a board holds where it is and which way it faces; the drawing inside it sits at zero.

Each way of making a board, drawn away from the fixture: the board's Placement is where the drawing started (a
rectangle's corner, a circle's or polygon's centre, a line drawing's first point, a face's lowest corner) and faces
along the drawing's normal; the drawing and the extrusion inside sit at zero, the extrusion runs along the board's
own z; every world box is the one main gave before A47 (probes/H270-placement-inventory/before_H273.txt).
A mirror's own Placement stays at zero, and a linked copy's hidden definition sits at zero."""
import math
from common import V
from scenario.context import face, ok, only

requires = ()

G = {"normal": [0, 0, 1], "origin": [2000, 1000, 0]}
TILT = [0.5, 0, math.sqrt(0.75)]


def _push(rid, body, d=18):
    return {"id": rid + "_p", "type": "new_board", "target": {"rect": rid}, "distance": d, "body": body}


def _lines(prefix, pts):
    """A closed chain of lines, the last one carrying the outline (as the line tool sends it)."""
    out = []
    for i, (a, b) in enumerate(zip(pts, pts[1:] + pts[:1])):
        op = {"id": f"{prefix}{i}", "type": "line", "plane": {"origin": a, "normal": [0, 0, 1]}, "end": b}
        if i == len(pts) - 1:
            op["outline"] = pts
        out.append(op)
    return out


TRI = [[2000, 2000, 0], [2300, 2000, 0], [2000, 2200, 0]]
CASES = [
    # name, ops, board, start, normal, x axis, world box from main (before A47), drawing centred on zero
    ("rectangle", [{"id": "pose_r", "type": "rect", "plane": G, "size": [300, 200]}, _push("pose_r", "pose_rect")],
     "pose_rect", (2000, 1000, 0), (0, 0, 1), (1, 0, 0), (2000, 1000, 0, 2300, 1200, 18), False),
    ("circle", [{"id": "pose_c", "type": "circle", "plane": G, "radius": 100}, _push("pose_c", "pose_circle")],
     "pose_circle", (2000, 1000, 0), (0, 0, 1), (1, 0, 0), (1900, 900, 0, 2100, 1100, 18), True),
    ("polygon", [{"id": "pose_g", "type": "polygon", "plane": G, "radius": 100, "sides": 6},
                 _push("pose_g", "pose_poly")],
     "pose_poly", (2000, 1000, 0), (0, 0, 1), (1, 0, 0), (1900, 913.397, 0, 2100, 1086.603, 18), True),
    ("line outline", _lines("pose_l", TRI) + [_push("pose_l2", "pose_line")],
     "pose_line", (2000, 2000, 0), (0, 0, 1), (1, 0, 0), (2000, 2000, 0, 2300, 2200, 18), False),
    ("region", [{"id": "pose_rg", "type": "new_board", "body": "pose_region", "distance": 18, "target": {"region": {
        "outline": [[2400, 1000, 0], [2700, 1000, 0], [2700, 1200, 0], [2400, 1200, 0]], "holes": [],
        "normal": [0, 0, 1]}}}],
     "pose_region", (2400, 1000, 0), (0, 0, 1), (1, 0, 0), (2400, 1000, 0, 2700, 1200, 18), False),
    ("face pull", [{"id": "pose_fr", "type": "rect", "plane": G, "size": [300, 200]}, _push("pose_fr", "pose_base"),
                   {"id": "pose_f", "type": "new_board", "body": "pose_face", "distance": 30,
                    "target": {"face": face("pose_base", [0, 0, 1], [2100, 1100, 18])}}],
     "pose_face", (2000, 1000, 18), (0, 0, 1), (1, 0, 0), (2000, 1000, 18, 2300, 1200, 48), False),
    ("drawn on a face", [{"id": "pose_or", "type": "rect", "plane": G, "size": [300, 200]}, _push("pose_or", "pose_under"),
                         {"id": "pose_o", "type": "rect", "size": [100, 50],
                          "plane": {"on": face("pose_under", [0, 0, 1], [2050, 1050, 18])}},
                         _push("pose_o", "pose_on", 30)],
     "pose_on", (2050, 1050, 18), (0, 0, 1), (1, 0, 0), (2050, 1050, 18, 2150, 1100, 48), False),
    ("on a wall", [{"id": "pose_w", "type": "rect", "plane": {"normal": [1, 0, 0], "origin": [2000, 1000, 100]},
                    "size": [300, 200]}, _push("pose_w", "pose_wall")],
     "pose_wall", (2000, 1000, 100), (1, 0, 0), (0, 1, 0), (2000, 1000, 100, 2018, 1300, 300), False),
    ("tilted", [{"id": "pose_t", "type": "rect", "plane": {"normal": TILT, "origin": [2000, 1000, 0]},
                 "size": [300, 200]}, _push("pose_t", "pose_tilt")],
     "pose_tilt", (2000, 1000, 0), tuple(TILT), (0, 1, 0), (1826.795, 1000, 0, 2009, 1300, 115.588), False),
]


def _close(a, b, tol=1e-6):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def _pose_checks(model, bid, start, normal, xaxis, box, centred):
    board = model.body(bid)
    pl = board.Placement
    ext = board.Tip
    drawing = ext.Profile[0] if getattr(ext, "Profile", None) else ext.Base
    local = drawing.Shape.BoundBox
    corner = centred or any(v.Point.Length < 1e-6 for v in drawing.Shape.Vertexes)
    bb = model.world_shape(board).BoundBox
    world = tuple(round(v, 3) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax))
    grain = model.grain_world(board)
    if ext.TypeId == "PartDesign::Pad":
        extrude_ok = not ext.Reversed
        extrude_detail = (ext.TypeId, ext.Reversed)
    else:
        extrude_ok = ext.Placement.isIdentity() and _close(ext.Dir, (0, 0, 1))
        extrude_detail = (ext.Placement, tuple(ext.Dir))
    return [
        ("the board is where its drawing started", _close(pl.Base, start), tuple(pl.Base)),
        ("the board faces along the drawing's normal", _close(pl.Rotation.multVec(V(0, 0, 1)), normal),
         tuple(pl.Rotation.multVec(V(0, 0, 1)))),
        ("the board's x runs along the drawing's x", _close(pl.Rotation.multVec(V(1, 0, 0)), xaxis),
         tuple(pl.Rotation.multVec(V(1, 0, 0)))),
        ("the drawing inside sits at zero", drawing.Placement.isIdentity() and corner and
         (not centred or _close((local.Center.x, local.Center.y, local.Center.z), (0, 0, 0))),
         (drawing.Placement, local)),
        ("the extrusion runs along the board's own z", extrude_ok, extrude_detail),
        ("the world box is the one before A47", _close(world, box, 2e-3), world),
        ("the grain lies in the board's face", abs(grain.dot(V(*normal))) < 1e-6 and abs(grain.Length - 1) < 1e-6,
         tuple(grain)),
    ]


def run(ctx):
    FIX = ctx.FIX
    for name, ops, bid, start, normal, xaxis, box, centred in CASES:
        made = {o["body"] for o in ops if o.get("type") == "new_board"}
        ctx.step(f"board pose: {name}", FIX + ops, lambda st, a, b, ops=ops, bid=bid, start=start, normal=normal,
                 xaxis=xaxis, box=box, centred=centred, made=made: [ok(st, len(ops)), only(a, b, made)] +
                 _pose_checks(ctx.S.model, bid, start, normal, xaxis, box, centred))

    # A tilted board's grain runs along its longest edge as it stands (A47 + M03): 300 along y here.
    tilt_ops = CASES[-1][1]
    ctx.step("board pose: tilted grain along the long edge", FIX + tilt_ops, lambda st, a, b: [
        ok(st, 2), ("grain along world y", _close(ctx.S.model.grain_world(ctx.S.model.body("pose_tilt")), (0, 1, 0)),
                    tuple(ctx.S.model.grain_world(ctx.S.model.body("pose_tilt"))))])

    # A mirror's position is its plane: its own Placement stays at zero, after a move too.
    rect = CASES[0][1]
    mirror = rect + [{"id": "pose_m", "type": "mirror", "targets": ["pose_rect"], "new_ids": ["pose_mirror"],
                      "group": "pose_pair", "plane": {"point": [1900, 0, 0], "normal": [1, 0, 0]}},
                     {"id": "pose_mm", "type": "move", "targets": ["pose_mirror"], "vector": [0, 100, 0]}]
    ctx.step("board pose: a mirror's own Placement stays at zero", FIX + mirror, lambda st, a, b: [
        ok(st, 4), ("mirror Placement is zero", ctx.S.model.body("pose_mirror").Placement.isIdentity(),
                    ctx.S.model.body("pose_mirror").Placement),
        ("mirror box mirrors the moved board", b["boards"]["pose_mirror"]["box"] == (1500, 1100, 0, 1800, 1300, 18),
         b["boards"].get("pose_mirror"))])

    # A linked copy: the hidden definition sits at zero, each link holds where it is.
    copy = rect + [{"id": "pose_cp", "type": "move", "targets": ["pose_rect"], "vector": [0, 500, 0], "copy": True,
                    "new_ids": ["pose_copy"]}]
    def linked(st, a, b):
        m = ctx.S.model
        dfn = m.definition(m.body("pose_copy"))
        return [ok(st, 3),
                ("the definition sits at zero", dfn.Placement.isIdentity(), dfn.Placement),
                ("each link is where its board is", _close(m.body("pose_rect").Placement.Base, (2000, 1000, 0)) and
                 _close(m.body("pose_copy").Placement.Base, (2000, 1500, 0)),
                 (m.body("pose_rect").Placement, m.body("pose_copy").Placement)),
                ("the copy's box is 500 along y", b["boards"]["pose_copy"]["box"] == (2000, 1500, 0, 2300, 1700, 18),
                 b["boards"].get("pose_copy"))]
    ctx.step("board pose: a linked copy's definition sits at zero", FIX + copy, linked)
