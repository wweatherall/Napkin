"""T189: replay one model through five rigid transforms and compare FreeCAD's answers."""
from itertools import product
from math import isclose

import FreeCAD as App

from export import material_of
from scenario.context import face
from scenario.moved import transform_direction, transform_ops, transform_point
from session import Session, canon

requires = ()

BOX_TOL = 1e-3
MOVED_BOARDS = {"ring", "ring_copy_1", "ring_copy_2", "ring_mirror"}


def _rect(oid, origin, size):
    # Center the local Y span so the same profile also represents its reflection.
    return dict(id=oid, type="rect", plane={"origin": origin, "normal": [0, 0, 1]},
                x=[2, 0, 0], size=size, corner=[0, -size[1] / 2])


def _board(oid, profile, distance, **fields):
    return dict(id=oid + "_board", type="new_board", body=oid, target={"rect": profile},
                distance=distance, **fields)


def _piece():
    return [
        _rect("seat_rect", [13, 24, 31], [140, 90]),
        _board("seat", "seat_rect", 18),
        _rect("top_rect", [12, 24, 149], [160, 100]),
        _board("top", "top_rect", 16),
        dict(id="push_top", type="resize_stock", distance=7,
             target={"face": face("top", [0, 0, 1], [101, 35, 165])}),
        dict(id="post_rect", type="rect", x=[1, 0, 0], size=[28, 16], corner=[0, -8],
             plane={"on": face("seat", [0, 0, 1], [48, 32, 49])}),
        _board("post", "post_rect", 24,
               fit={"target_body": "top", "face": {"normal": [0, 0, -1], "point": [65, 32, 149]}, "fit_mode": 0}),
        dict(id="pin_circle", type="circle", radius=8, center=[12, 0],
             plane={"on": face("seat", [0, 0, 1], [100, 42, 49]), "xdir": [1, 0, 0]}),
        _board("pin", "pin_circle", 32),
        dict(id="ring_board", type="new_board", body="ring", distance=10,
             target={"region": {
                 "outline": [[31, 27, 181], [102, 27, 181], [102, 60, 181], [31, 60, 181]],
                 "holes": [[[46, 36, 181], [61, 36, 181], [61, 44, 181], [46, 44, 181]]],
                 "normal": [0, 0, 1],
             }}),
        dict(id="frame_group", type="make_assembly", targets=["top", "post"], new_id="frame"),
        dict(id="paint_seat", type="set_material", targets=["seat", "ring"], material="white-oak"),
        dict(id="grain_seat", type="turn_grain", targets=["seat"]),
        dict(id="move_ring", type="move", targets=["ring"], vector=[23, -17, 11]),
        dict(id="copy_ring", type="move", targets=["ring"], vector=[230, 146, 60],
             copy=True, divide=True, count=2, new_ids=["ring_copy_1", "ring_copy_2"]),
        dict(id="mirror_ring", type="mirror", targets=["ring_copy_1"], new_ids=["ring_mirror"],
             group="ring_pair", plane={"point": [251, 37, 52], "normal": [2, 0, 0]}),
    ]


def _transforms():
    zero = App.Vector()
    shift = App.Placement(App.Vector(105, -67, 28), App.Rotation()).toMatrix()
    mirror = App.Matrix()
    mirror.scale(-1, 1, 1)
    turns = {f"turn {axis}": App.Placement(zero, App.Rotation(App.Vector(*xyz), 90)).toMatrix()
             for axis, xyz in zip("xyz", ((1, 0, 0), (0, 1, 0), (0, 0, 1)))}
    return {"translation": shift, **turns, "mirror x": mirror}


def _box(bb):
    return bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax


def _build(ctx, label, ops):
    session = Session(None)
    try:
        session.sync(ops)
        statuses = session.status()
        refusals = [(s["id"], s["type"], s.get("message")) for s in statuses if s["status"] != "ok"]
        expected_ids = [op["id"] for op in ops]
        actual_ids = [status["id"] for status in statuses]
        ctx.check(f"moved: {label}: every op accepted", not refusals and expected_ids == actual_ids,
                  refusals or (expected_ids, actual_ids))
        model = session.model
        boards = {}
        for bid, obj in model.bodies().items():
            shape = model.world_shape(obj)
            solids = shape.Solids
            center = solids[0].CenterOfMass if len(solids) == 1 else None
            boards[bid] = dict(volume=shape.Volume, box=_box(shape.BoundBox), center=center,
                               grain=model.grain_world(obj), material=material_of(model, obj))
        groups = {gid: sorted(member.BodyId for member in model.assembly_members(group)) for gid, group in model.assemblies().items()}
        return boards, groups
    finally:
        session.close()


def _transform_box(box, T):
    corners = [transform_point(T, xyz) for xyz in product(*zip(box[:3], box[3:]))]
    return tuple(f(values) for f in (min, max) for values in zip(*corners))


def _same_box(expected, actual):
    return all(isclose(a, b, rel_tol=0, abs_tol=BOX_TOL) for a, b in zip(expected, actual))


def _same_grain(expected, actual):
    # Wood grain describes an axis, so either sign represents the same grain.
    return min((expected - actual).Length, (expected + actual).Length) <= 1e-6


def _compare(ctx, label, T, before, after):
    original, original_groups = before
    moved, moved_groups = after
    same_ids = original.keys() == moved.keys() and original_groups.keys() == moved_groups.keys()
    ctx.check(f"moved: {label}: same ids", same_ids,
              ((sorted(original), sorted(original_groups)), (sorted(moved), sorted(moved_groups))))

    move_mirror_differences = {}
    for name, key, transform, equal in (
        ("volumes equal", "volume", lambda v: v, lambda a, b: isclose(a, b, rel_tol=1e-9, abs_tol=1e-3)),
        ("boxes transformed", "box", lambda b: _transform_box(b, T), _same_box),
        ("centers of mass transformed", "center", lambda p: transform_point(T, p) if p is not None else None,
         lambda a, b: a is not None and b is not None and (a - b).Length <= BOX_TOL),
        ("grain transformed", "grain", lambda g: transform_direction(T, g), _same_grain),
    ):
        differences = {}
        for bid in original.keys() & moved.keys():
            expected = transform(original[bid][key])
            actual = moved[bid][key]
            if not equal(expected, actual):
                differences[bid] = (expected, actual)
        ctx.check(f"moved: {label}: {name}", same_ids and not differences, differences)
        affected = MOVED_BOARDS.intersection(differences)
        if affected:
            move_mirror_differences[name] = {bid: differences[bid] for bid in sorted(affected)}

    before_materials = {bid: board["material"] for bid, board in original.items()}
    after_materials = {bid: board["material"] for bid, board in moved.items()}
    ctx.check(f"moved: {label}: materials and groups equal",
              before_materials == after_materials and original_groups == moved_groups,
              ((before_materials, original_groups), (after_materials, moved_groups)))
    ctx.check(f"moved: {label}: move and mirror agree",
              MOVED_BOARDS <= original.keys() & moved.keys()
              and original_groups.get("ring_pair") == moved_groups.get("ring_pair") == ["ring_copy_1", "ring_mirror"]
              and all(before_materials[bid] == after_materials[bid] for bid in MOVED_BOARDS)
              and not move_mirror_differences, move_mirror_differences)


def _probe_frame(ctx, op, label, T, legacy_box):
    """Measure reported frame limitations separately from the strict model comparison."""
    body = "frame_probe"
    ops = [op, _board(body, op["id"], 10)]
    before, _ = _build(ctx, op["id"] + " original", ops)
    after, _ = _build(ctx, op["id"] + " " + label, transform_ops(ops, T))
    if body not in before or body not in after:
        return  # The acceptance checks above already identify the failed op.
    expected = _transform_box(before[body]["box"], T)
    actual = after[body]["box"]
    known = legacy_box(expected)
    agrees = _same_box(expected, actual)
    if not agrees:
        print(f"FINDING moved: {label}: {op['id']} ({op['type']}) "
              f"expected {tuple(round(v, 3) for v in expected)}, got {tuple(round(v, 3) for v in actual)}",
              flush=True)
    ctx.check(f"moved: {label}: {op['id']} frame bounds",
              agrees or _same_box(known, actual), (expected, known, actual))


def _check_unit_normal(ctx, T):
    # A face normal can arrive slightly rounded, as allowed by the op contract.
    op = dict(id="rounded_face_probe", type="resize_stock", distance=1,
              target={"face": face("seat", [0, 0, 0.9995], [21, 35, 49])})
    moved, = transform_ops([op], T)
    normal = App.Vector(*moved["target"]["face"]["normal"])
    ctx.check("moved: turn x: transformed face normal is unit length",
              (normal - App.Vector(0, -1, 0)).Length < 1e-12, normal)


def run(ctx):
    ops = _piece()
    original = _build(ctx, "original", ops)
    boards, _ = original
    expected_boxes = {
        "ring": (54, 10, 192, 125, 43, 202),
        "ring_copy_1": (169, 83, 222, 240, 116, 232),
        "ring_copy_2": (284, 156, 252, 355, 189, 262),
        "ring_mirror": (262, 83, 222, 333, 116, 232),
    }
    ctx.check("moved: original: move, divided copies and mirror reach their expected positions",
              all(bid in boards and _same_box(expected, boards[bid]["box"])
                  for bid, expected in expected_boxes.items()))
    transforms = _transforms()
    _check_unit_normal(ctx, transforms["turn x"])
    for label, transform in transforms.items():
        moved_ops = transform_ops(ops, transform)
        restored = transform_ops(moved_ops, transform.inverse())
        ctx.check(f"moved: {label}: inverse restores ops", canon(restored) == canon(ops))
        _compare(ctx, label, transform, original, _build(ctx, label, moved_ops))

    # Without an explicit x, a horizontal rectangle chooses world X again after the turn.
    implicit_rect = dict(id="implicit_rect", type="rect", size=[140, 90],
                         plane={"origin": [13, 24, 31], "normal": [0, 0, 1]})
    _probe_frame(ctx, implicit_rect, "turn z", transforms["turn z"],
                 lambda _: (-24, 13, 31, 116, 103, 41))

    # Reconstructing a right-handed frame flips the local y sign after a reflection.
    offset_polygon = dict(id="offset_polygon", type="polygon", center=[11, 13], radius=12, sides=5,
                          plane={"origin": [43, 35, 80], "normal": [0, 0, 1], "xdir": [1, 0, 0]})
    _probe_frame(ctx, offset_polygon, "mirror x", transforms["mirror x"],
                 lambda box: tuple(v - 26 if i in (1, 4) else v for i, v in enumerate(box)))
