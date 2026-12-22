"""H189: check each collected CONTRACT against handler reads, rejections, and session.creations."""
import json
import os
import sys

import FreeCAD as App
import Part

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import OpError
from field_audit import AuditedDict
from model import Model
from plane_fit import MODES
from copy import deepcopy
from scenario.moved import _transform, transform_ops
import op_contracts
from session import OLD_FILE_MSG, Session, creations
from update_old_files import upgrade_op

R = [0, 0]


def check(name, condition, detail=""):
    R[0 if condition else 1] += 1
    print(("PASS " if condition else "FAIL ") + name + ("" if condition or not detail else f" ({detail})"), flush=True)


def _sample_value(spec, fname=""):
    kind = spec["kind"]
    if kind == "Plane":
        return {"origin": [0, 0, 0], "normal": [0, 0, 1]}
    if kind in ("number", "float-convertible"):
        return max(float(spec.get("min", 1.0)) * 10.0, 10.0)
    if kind in ("integer", "int-convertible"):
        return int(spec.get("min", spec.get("default", 1)))
    if kind == "bool":
        return not bool(spec.get("default", False))
    if kind in ("string", "nonempty string"):
        if spec.get("choices"):
            return spec["choices"][0]
        if fname == "material":
            return "white-oak"
        if fname == "value":
            return "150mm"
        return "sample_str"
    if kind == "[string]":
        return ["sample_id"]
    if kind == "[number, number]":
        return list(spec.get("default", [5.0, 5.0]))
    if kind == "[number, number, number]":
        if fname == "mid":
            return [5.0, 5.0, 0.0]
        return [10.0, 0.0, 0.0]
    if kind == "[[number, number, number]]":
        if fname == "poles":
            return [[0.0, 0.0, 0.0], [10.0, 10.0, 0.0], [20.0, 10.0, 0.0], [30.0, 0.0, 0.0]]
        return [[0.0, 0.0, 0.0], [10.0, 0.0, 0.0], [10.0, 10.0, 0.0]]
    if kind == "Target":
        return {"rect": "sample_rect"}
    if kind == "FitSpec":
        return {"target_body": "sample_body", "face": {"normal": [0.0, 0.0, -1.0], "point": [0.0, 0.0, 0.0]}, "fit_mode": 0}
    if kind == "Point":
        return [200, 50, 0]
    if kind in ("finite-number", "finite number"):
        return 1.0
    if kind == "UnitDirection":
        return [0, 1, 0]
    if kind == "Direction":
        return [0, 0, 2]
    if kind == "Displacement":
        return [200, 0, 0]
    if kind == "FaceRef":
        return {"body": "sample_body", "normal": [0.0, 0.0, 1.0], "point": [50.0, 50.0, 18.0]}
    if kind in ("FacePlane", "TieFace"):
        return {"point": [0, 200, 0], "normal": [0, 2, 0]}
    if kind == "TapeEnd":
        return {"point": [0, 0, 0], "body": "sample_body"}
    if kind == "TapeMeasure":
        return {"a": {"point": [0, 0, 0], "body": "sample_body"}, "b": {"point": [100, 0, 0]}}
    if kind == "TieSwitches":            # H699: the preferences' ties switches an action was made under
        return {"between_faces": True, "corner": True, "drawn_on_face": True}
    if kind == "PropertySnapshot":
        return {"value": "sample", "expression": ""}
    if kind in ("any", "CutRef", "AssemblyCopyIds", "[EdgeRef]", "[op]", "BoardSteps"):   # BoardSteps: set by its op (T347)
        return None
    raise ValueError(f"unsupported contract field kind: {kind!r}")


_SEQ = [0]


def _next_tag(prefix):
    _SEQ[0] += 1
    return f"{prefix}_{_SEQ[0]}"


def _make_board(m, prefix="b", origin_x=0.0, origin_z=0.0):
    rid = _next_tag(f"r_{prefix}")
    bid = _next_tag(prefix)
    m.apply({"id": rid, "type": "rect", "plane": {"origin": [origin_x, 0, origin_z], "normal": [0, 0, 1]}, "size": [100, 100]})
    m.apply({"id": _next_tag(f"nb_{prefix}"), "type": "new_board", "target": {"rect": rid}, "distance": 18, "body": bid})
    return bid


def _prepare_op(m, op_id, contract, include_optional, shared):
    try:
        return _prepare_op_inner(m, op_id, contract, include_optional, shared)
    except Exception:
        import traceback
        print(f"_prepare_op raised for op {contract.get('type')!r} ({op_id}):\n{traceback.format_exc()}", flush=True)
        raise


def _prepare_op_inner(m, op_id, contract, include_optional, shared):
    op_type = contract["type"]
    op = {"id": op_id, "type": op_type}
    for name, spec in contract["fields"].items():
        if spec.get("required", True) or include_optional:
            op[name] = _sample_value(spec, name)
    if op_type in ("set_material", "turn_grain", "hide"):
        if "plain" not in shared:
            shared["plain"] = _make_board(m, "plain")
        op["targets"] = [shared["plain"]]
    elif op_type in ("delete", "make_component"):
        bid = _make_board(m, op_type)
        if "targets" in op:
            op["targets"] = [bid]
        if "body" in op:
            op["body"] = bid
    elif op_type == "make_assembly":
        op["targets"] = [_make_board(m, "asm")]
        op["new_id"] = _next_tag("asm")
    elif op_type == "ungroup":
        pair = [_make_board(m, "ug"), _make_board(m, "ug")]
        m.apply({"id": _next_tag("as"), "type": "make_assembly", "targets": pair, "new_id": _next_tag("ug_asm")})
        op["targets"] = pair[:1]
    elif op_type == "detach":
        src = _make_board(m, "arr")
        c1, c2 = _next_tag("arr_c"), _next_tag("arr_c")
        m.apply({"id": _next_tag("mv"), "type": "move", "targets": [src], "vector": [200, 0, 0],
                 "copy": True, "count": 2, "new_ids": [c1, c2]})
        op["targets"] = [c1]
    elif op_type == "array_number":
        src, row = _make_board(m, "row"), _next_tag("mv")
        m.apply({"id": row, "type": "move", "targets": [src], "vector": [200, 0, 0],
                 "copy": True, "count": 2, "new_ids": [_next_tag("row_c"), _next_tag("row_c")]})
        op.update(body=src, row=row)
        if include_optional:
            op.update(number=4, new_ids=[_next_tag("row_c")])
    elif op_type == "array_spacing":
        src, row = _make_board(m, "row"), _next_tag("mv")
        m.apply({"id": row, "type": "move", "targets": [src], "vector": [200, 0, 0],
                 "copy": True, "count": 2, "new_ids": [_next_tag("row_c"), _next_tag("row_c")]})
        op.update(body=src, row=row, vector=[0, 355.6, 0])
    elif op_type == "make_unique":
        src = _make_board(m, "comp")
        c1 = _next_tag("comp_c")
        m.apply({"id": _next_tag("mv"), "type": "move", "targets": [src], "vector": [200, 0, 0],
                 "copy": True, "count": 1, "new_ids": [c1]})
        op["targets"] = [c1]
    elif op_type == "move":
        bid = _make_board(m, "moving")
        op["targets"] = [bid]
        if include_optional:
            aid = _next_tag("source_asm")
            m.apply({"id": _next_tag("as"), "type": "make_assembly", "targets": [bid], "new_id": aid})
            op.update(groups={aid: [_next_tag("copy_asm")]}, new_ids=[_next_tag("moved_copy")])
            del op["cut"]  # Cut dispatch is exercised separately.
    elif op_type == "rotate":
        bid = _make_board(m, "turned")
        op["targets"] = [bid]
        if include_optional:            # copy: one linked copy of the board's whole assembly, then turned
            aid = _next_tag("turned_asm")
            m.apply({"id": _next_tag("as"), "type": "make_assembly", "targets": [bid], "new_id": aid})
            op.update(groups={aid: [_next_tag("turned_copy_asm")]}, new_ids=[_next_tag("turned_copy")])
    elif op_type == "mirror":
        op["targets"] = [_make_board(m, "mirrored")]
        if include_optional:
            op.update(replace=False, new_ids=[_next_tag("mirror_copy")], group=_next_tag("mirror_asm"))
    elif op_type == "fit":
        if include_optional:
            origin, normal, point = -200, [2, 0, 0], [-100, 0, 0]
        else:
            origin, normal, point = 200, [-1, 0, 0], [200, 0, 0]
        op.update(body=_make_board(m, "fit_src"), target_body=_make_board(m, "fit_dst", origin_x=origin),
                  axis=0, face={"normal": normal, "point": point}, fit_mode=0)
    elif op_type == "untie":              # H699: a board drawn between two others, tied to both
        _make_board(m, "untie_l", origin_x=5000.0)
        _make_board(m, "untie_r", origin_x=5200.0)
        rid, bid = _next_tag("r_untie"), _next_tag("untied")
        m.apply({"id": rid, "type": "rect", "plane": {"origin": [5100.0, 0, 0], "normal": [0, 0, 1]}, "size": [100, 100]})
        m.apply({"id": _next_tag("nb_untie"), "type": "new_board", "target": {"rect": rid}, "distance": 18, "body": bid,
                 "ties": {"between_faces": True}})
        op["body"] = bid
        if "tie" in op:
            op["tie"] = f"tie:{bid}:0:-1"
    elif op_type == "rename":
        op.update(kind="board", object_id=_make_board(m, "named"))
    elif op_type == "set_board_tip":      # T312: a board's one shape step (past the end means its last)
        op.update(body=_make_board(m, "stepped"), step=1)
        if include_optional:              # T347: a group's click names each board's own step
            op.update(members={op["body"]: 1, _make_board(m, "stepped_too", origin_x=250.0): 1})
    elif op_type == "board_apply_step":   # H446: a board with a cut, shown at step 1; the cut applied on its own
        bid = _make_board(m, "applied")
        rid, pid = _next_tag("r_cut"), _next_tag("pp_cut")
        cut = [{"id": rid, "type": "rect", "size": [10, 10],
                "plane": {"on": {"body": bid, "normal": [0, 0, 1], "point": [50, 50, 18]}}},
               {"id": pid, "type": "push_pull", "target": {"rect": rid}, "distance": -5}]
        for o in cut:
            m.apply(o)
        m.apply({"id": _next_tag("st"), "type": "set_board_tip", "body": bid, "step": 1})
        op.update(body=bid, at=1, step=2, ops=cut)
    elif op_type == "property_edit":
        bid = _make_board(m, "property")
        obj = m.body(bid)
        op.update(body=bid, object=obj.Name, property="Label", value=42, mode="value")
        if include_optional:
            # a tape reading for the board's x position: from the origin to another board's near side
            other = _make_board(m, "property_tape", origin_x=250.0)
            op.update(property="Placement.Base.x", value="")
            op["tape"] = {"a": {"point": [0, 0, 0]}, "b": {"point": [250, 0, 0], "body": other},
                          "along": [1, 0, 0], "factor": 0.5}
            from object_properties import describe
            row = next(f for f in describe(obj)["fields"] if f["path"] == "Placement.Base.x")
            op["expected"] = {"value": row["value"], "expression": row["expression"]}
    elif op_type == "push_pull":
        bid = _make_board(m, "pushed")
        op.update(target={"face": {"body": bid, "normal": [0, 0, 1], "point": [50, 25, 18]}},
                  distance=-5 if include_optional else "5")
        if include_optional:
            op.update(outside=False, through=False, to_face={"normal": [0, 0, 2], "point": [50, 25, 13]}, reach=[bid])
            other = _make_board(m, "pushed_tape", origin_x=250.0)
            op["tape"] = {"a": {"point": [0, 0, 0], "body": other}, "b": {"point": [5, 0, 0], "body": other}, "along": [1, 0, 0]}
    elif op_type == "unfit":
        ba = _make_board(m, "fit_a", origin_x=0.0)
        bb = _make_board(m, "fit_b", origin_x=200.0)
        m.apply({"id": _next_tag("fit"), "type": "fit", "body": ba, "target_body": bb,
                 "axis": 0, "face": {"normal": [-1.0, 0.0, 0.0], "point": [200.0, 0.0, 0.0]}, "fit_mode": 0})
        op["body"] = ba
        op["axis"] = 0
        op["value"] = "150mm"
    elif op_type == "new_board":
        rid = _next_tag("nb_r")
        m.apply({"id": rid, "type": "rect", "plane": {"origin": [0.0, 0.0, 0.0], "normal": [0.0, 0.0, 1.0]}, "size": [100.0, 50.0]})
        tb = _make_board(m, "nb_tgt", origin_z=200.0)
        aid = _next_tag("nb_a")
        m.apply({"id": _next_tag("as"), "type": "make_assembly", "targets": [tb], "new_id": aid})
        op["target"] = {"rect": rid}
        op["distance"] = 18.0
        op["body"] = _next_tag("nb_b")
        if "tape" in op:
            op["tape"] = {"a": {"point": [0, 0, 0], "body": tb}, "b": {"point": [18, 0, 0], "body": tb}, "along": [1, 0, 0]}
        op["assembly"] = aid
        op["fit"] = {"target_body": tb, "face": {"normal": [0.0, 0.0, -1.0], "point": [0.0, 0.0, 200.0]}, "fit_mode": 0}
        op.pop("group", None)             # The legacy group has its own sample below.
        op.pop("support", None)           # This drawing is on the ground.
        op.pop("to_face", None)           # A share of the way to a face can't go with a fit: own sample below (T345).
        if include_optional:
            op["outside"] = False         # Assembly and fit are exercised on the ordinary new-board path.
            op["copies"] = {}             # On the ground there's no row: the piece lands once (A73, H665).
    elif op_type == "solid":
        op.update(kind="union", targets=[_make_board(m, "solid_a"), _make_board(m, "solid_b", origin_x=50)])
    elif op_type in ("fillet", "chamfer"):
        bid = _make_board(m, op_type)
        op["targets"] = [{"body": bid, "a": [0.0, 0.0, 18.0], "b": [100.0, 0.0, 18.0]}]
        if op_type == "chamfer":
            # Numeric chamfers need a size; only the point mode derives it from the edge.
            op.setdefault("size", 10.0)
            if include_optional:
                op["kind"] = "distances"
        if include_optional:
            # Two actual faces meeting the selected edge, with their original snap points (H717).
            lo = _make_board(m, "stop_lo", origin_x=-80.0, origin_z=18.0)
            hi = _make_board(m, "stop_hi", origin_x=80.0, origin_z=18.0)
            op.update(stop_start=[20.0, 0.0, 18.0], stop_end=[80.0, 0.0, 18.0],
                      stop_start_face={"body": lo, "normal": [1, 0, 0], "point": [20, 50, 25]},
                      stop_end_face={"body": hi, "normal": [-1, 0, 0], "point": [80, 50, 25]})
    elif op_type == "bake":               # T415: a board's fillet becomes an ordinary step
        bid = _make_board(m, "baked")
        fid = _next_tag("fl_bake")
        m.apply({"id": fid, "type": "fillet", "radius": 2,
                 "targets": [{"body": bid, "a": [0.0, 0.0, 18.0], "b": [100.0, 0.0, 18.0]}]})
        op.update(body=bid, of=fid)
    elif op_type in ("profile_cut", "profile_add"):
        bid = _make_board(m, "profiled")
        top = {"body": bid, "normal": [0.0, 0.0, 1.0], "point": [50.0, 50.0, 18.0]}
        op["face"] = top
        op["profile"] = {"name": "cove"}
        edge = {"body": bid, "a": [0.0, 0.0, 18.0], "b": [100.0, 0.0, 18.0]}
        if op_type == "profile_add":        # fills an inside corner: a wall along the back edge
            wid = _next_tag("wall")
            m.apply({"id": wid, "type": "rect", "plane": {"on": dict(top, point=[0.0, 80.0, 18.0])}, "size": [100, 20]})
            m.apply({"id": _next_tag("wp"), "type": "push_pull", "target": {"rect": wid}, "distance": 30})
            edge = {"body": bid, "a": [0.0, 80.0, 18.0], "b": [100.0, 80.0, 18.0]}
        op["targets"] = [edge]
        op["size"] = 4.0
        op.pop("width", None)
        op.pop("depth", None)
    elif op_type == "hole":
        bid = _make_board(m, "holed")
        op["face"] = {"body": bid, "normal": [0.0, 0.0, 1.0], "point": [50.0, 50.0, 18.0]}
        op["center"] = [50.0, 50.0, 18.0]
        op["diameter"] = 4.4
        if include_optional:            # a blind countersunk #8
            op.update(depth_type="blind", depth=12.0, cut_type="countersink", cut_diameter=8.1, cut_depth=3.0,
                      cut_angle=82.0, preset="#8")
    elif op_type == "resize_stock":
        bid = _make_board(m, "rs")
        op["target"] = {"face": {"body": bid, "normal": [0.0, 0.0, 1.0], "point": [50.0, 25.0, 18.0]}}
        op["distance"] = 5.0
    elif op_type == "loft":
        r1 = _next_tag("lf_r1")
        if include_optional:
            m.apply({"id": r1, "type": "rect", "plane": {"origin": [0.0, 0.0, 0.0], "normal": [0.0, 0.0, 1.0]}, "size": [40.0, 40.0]})
            op["sections"] = [{"rect": r1}]
            op["apex"] = [20.0, 20.0, 50.0]
            op["cut"] = False
            op["body"] = _next_tag("lf_b")
        else:
            r2 = _next_tag("lf_r2")
            m.apply({"id": r1, "type": "rect", "plane": {"origin": [0.0, 0.0, 0.0], "normal": [0.0, 0.0, 1.0]}, "size": [40.0, 40.0]})
            m.apply({"id": r2, "type": "rect", "plane": {"origin": [0.0, 0.0, 60.0], "normal": [0.0, 0.0, 1.0]}, "size": [20.0, 20.0]})
            op["sections"] = [{"rect": r1}, {"rect": r2}]
            op["body"] = _next_tag("lf_b")
    elif op_type == "sweep":
        r1 = _next_tag("sw_r1")
        l1 = _next_tag("sw_l1")
        m.apply({"id": r1, "type": "rect", "plane": {"origin": [0.0, 0.0, 0.0], "normal": [0.0, 0.0, 1.0]}, "size": [20.0, 20.0]})
        m.apply({"id": l1, "type": "line", "plane": {"origin": [10.0, 10.0, 0.0], "normal": [0.0, 1.0, 0.0]}, "end": [10.0, 10.0, 50.0]})
        op["profile"] = {"rect": r1}
        op["path"] = [l1]
        op["body"] = _next_tag("sw_b")
    return op


def _resolve_path(op, dotted):
    cur = op
    for part in dotted.split("."):
        if part == "*" and isinstance(cur, dict):
            return [item for value in cur.values() for item in (value if isinstance(value, list) else [value])]
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def _check_result_contracts():
    def box(height, x=0, z=0):
        return Part.makeBox(20, 10, height, App.Vector(x, 0, z))

    def check_result(op, before, valid, broken, name, case=""):
        evaluate = dict(op_contracts.result_checks(op["type"]))[name]
        label = f"{op['type']}: {name}" + (f": {case}" if case else "")
        passed, detail = evaluate(op, before, valid)
        check(f"{label}: accepts correct solid", passed, detail)
        passed, detail = evaluate(op, before, broken)
        check(f"{label}: catches planted error", not passed, detail)

    before = {"shapes": {"source": box(20)}, "groups": {}, "fit_anchors": {},
              "links": {"source"}, "pulled_from": {}, "rows": {}, "mirrors": {}}
    moved = {"shapes": {"source": box(20, x=30)}, "fit_anchors": {}}
    moved_too_far = dict(moved, shapes={"source": box(20, x=31)})
    move = dict(type="move", targets=["source"], vector=[30, 0, 0])
    check_result(move, before, moved, moved_too_far, "board translation")

    copy = dict(move, copy=True, count=2, divide=True, new_ids=["one", "two"])
    copies = {"shapes": dict(before["shapes"], one=box(20, x=15), two=box(20, x=30))}
    short_copy = {"shapes": dict(copies["shapes"], two=box(20, x=15))}
    check_result(copy, before, copies, short_copy, "copy translation")
    passed, detail = dict(op_contracts.result_checks("move"))["copy translation"](
        copy, before, {"shapes": dict(copies["shapes"], source=box(20, x=1))})
    check("move: copy translation: catches source movement", not passed, detail)

    def turned(degrees):
        shape = box(20).copy()
        shape.rotate(App.Vector(0, 0, 0), App.Vector(0, 0, 1), degrees)
        return shape
    turn = dict(type="rotate", targets=["source"], centre=[0, 0, 0], axis=[0, 0, 1], angle=90)
    check_result(turn, before, {"shapes": {"source": turned(90)}, "fit_anchors": {}},
                 {"shapes": {"source": turned(-90)}, "fit_anchors": {}}, "turned")
    turn_copy = dict(turn, copy=True, new_ids=["one"])
    check_result(turn_copy, before, {"shapes": dict(before["shapes"], one=turned(90))},
                 {"shapes": dict(before["shapes"], one=turned(89))}, "turned", "copy")

    unique = dict(type="make_unique", targets=["source"])
    same = {"shapes": before["shapes"], "links": set()}
    check_result(unique, before, same, dict(same, links={"source"}), "unique shape and link")
    # Move a hole with the same volume and outer bounds. This must fail as a solid comparison.
    def drill(x):
        return Part.makeCylinder(2, 20, App.Vector(x, 5, 0))

    with_hole = dict(before, shapes={"source": box(20).cut(drill(5))})
    preserved = dict(same, shapes=with_hole["shapes"])
    shifted_hole = dict(same, shapes={"source": box(20).cut(drill(7))})
    check_result(unique, with_hole, preserved, shifted_hole, "unique shape and link", "hole")

    before_fit = {"shapes": {"source": box(20), "target": box(20, z=100)},
                  "fit_axis": App.Vector(0, 0, 1)}
    fit = dict(type="fit", body="source", target_body="target",
               face={"point": [0, 0, 100], "normal": [0, 0, -1]})
    fitted = {"shapes": {"source": box(100)}}
    off_plane = {"shapes": {"source": box(99.5)}}
    for mode, label in enumerate(MODES):
        check_result(dict(fit, fit_mode=mode), before_fit, fitted, off_plane, "fitted end", label)
    butt = dict(fit, fit_mode=MODES.index("Butt to plane"))
    passed, detail = dict(op_contracts.result_checks("fit"))["fitted end"](
        butt, before_fit, {"shapes": {"source": box(100.5)}})
    check("fit: Butt to plane: catches penetration past the plane", not passed, detail)


def _check_geometry_contracts(model):
    rect = {"id": "contract_rect", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [700, 0, 0]},
            "size": [100, 50]}
    face = {"body": "bottom", "normal": [0, 0, 1], "point": [200, 100, 18]}
    resize = {"id": "contract_resize", "type": "resize_stock", "distance": 5}
    board = {"id": "contract_board", "type": "new_board", "distance": 18, "body": "board"}
    region = {"outline": [[0, 0, 0], [10, 0, 0], [0, 10, 0]], "normal": [0, 0, 1]}

    model_refusals = [
        ("zero plane normal", dict(rect, plane=dict(rect["plane"], normal=[0, 0, 0])),
         "rect: plane.normal must be a nonzero direction"),
        ("misspelled plane normal", dict(rect, plane={"norml": [0, 0, 1], "origin": [700, 0, 0]}),
         "rect: plane has unknown field norml"),
        ("swapped face normal and point",
         dict(resize, target={"face": dict(face, normal=face["point"], point=face["normal"])}),
         "resize_stock: target.face.normal must have length 1"),
        ("rect x parallel to the plane normal", dict(rect, x=[0, 0, 1]),
         "rect: x must lie in the plane"),
    ]
    cases = model_refusals + [
        ("missing plane fields", dict(rect, plane={}), "rect: plane.normal is required"),
        ("mixed plane shapes", dict(rect, plane=dict(rect["plane"], on=face)),
         "rect: plane has unknown field normal"),
        ("nonfinite plane point", dict(rect, plane=dict(rect["plane"], origin=[float("inf"), 0, 0])),
         "rect: plane.origin must be a list of three finite numbers"),
        ("invalid legacy plane xdir", dict(rect, plane=dict(rect["plane"], xdir=[0, 0, 0])),
         "rect: plane.xdir must be a nonzero direction"),
        ("nested face requires a point", dict(rect, plane={"on": {"body": "bottom", "normal": [0, 0, 1]}}),
         "rect: plane.on.point is required"),
        ("nested face rejects extra fields", dict(rect, plane={"on": dict(face, index=3)}),
         "rect: plane.on has unknown field index"),
        ("nested face rejects an empty body", dict(rect, plane={"on": dict(face, body="")}),
         "rect: plane.on.body must be a nonempty string"),
        ("face normal outside rounding tolerance", dict(resize, target={"face": dict(face, normal=[0, 0, 1.0011])}),
         "resize_stock: target.face.normal must have length 1"),
        ("face point has exactly three components", dict(resize, target={"face": dict(face, point=[1, 2])}),
         "resize_stock: target.face.point must be a list of three finite numbers"),
        ("rect x too short", dict(rect, x=[1e-9, 0, 0]), "rect: x must be a nonzero direction"),
        ("rect x treats bool as a different kind", dict(rect, x=[True, 0, 0]),
         "rect: x must be a list of three finite numbers"),
        ("rect x must be finite", dict(rect, x=[float("nan"), 0, 0]),
         "rect: x must be a list of three finite numbers"),
        ("rect x on a face uses that face's normal",
         dict(rect, plane={"on": dict(face, normal=[1, 0, 0])}, x=[1, 0, 0]), "rect: x must lie in the plane"),
        ("axis-aligned normal keeps angular threshold", dict(rect, x=[10, 0, 0.00002]),
         "rect: x must lie in the plane"),
        ("rounded oblique normal still rejects off-plane x",
         dict(rect, plane=dict(rect["plane"], normal=[0.267, 0.535, 0.802]), x=[1, 0, 0]),
         "rect: x must lie in the plane"),
        ("target requires a variant", dict(board, target={}), "new_board: target must specify rect, face or region"),
        ("target rejects extra fields", dict(board, target={"profile": "r"}), "new_board: target has unknown field profile"),
        ("target cannot use two sources", dict(board, target={"rect": "r", "face": face, "region": region}),
         "new_board: target cannot combine rect and face"),
        ("target rect requires an ID", dict(board, target={"rect": 7}), "new_board: target.rect must be a nonempty string"),
        ("region requires an outline", dict(board, target={"region": {"normal": [0, 0, 1]}}),
         "new_board: target.region.outline is required"),
        ("region hole point reports both indices",
         dict(board, target={"region": dict(region, holes=[[[0, 0, float("-inf")]]])}),
         "new_board: target.region.holes[0][0] must be a list of three finite numbers"),
        ("region normal must be unit length", dict(board, target={"region": dict(region, normal=[0, 0, 2])}),
         "new_board: target.region.normal must have length 1"),
        ("region line IDs must be strings", dict(board, target={"region": dict(region, lines=[4])}),
         "new_board: target.region.lines must be a list of strings"),
    ]
    for name, op, expected in cases:
        problem = op_contracts.validate(op)
        check(f"H235 {name}", problem == expected, f"got={problem!r}")
    for name, op, expected in model_refusals:
        before = [obj.Name for obj in model.doc.Objects]
        actual = None
        try:
            model.apply(op)
        except OpError as error:
            actual = (str(error), error.about)
        check(f"H235 Model.apply refuses {name} with op ID", actual == (expected, (op["id"],)), actual)
        check(f"H235 Model.apply leaves no objects after {name}", [obj.Name for obj in model.doc.Objects] == before)

    accepts = [
        ("nonunit free-plane axis from the tilted circle scenario",
         {"id": "tilted_circle", "type": "circle", "plane": {"origin": [800, 0, 0], "normal": (1, 1, 1)}, "radius": 8}),
        ("documented plane xdir", dict(rect, plane=dict(rect["plane"], xdir=[1, 0, 0]))),
        ("nonunit rect x perpendicular to an attached plane", dict(rect, plane={"on": face}, x=[0, 200, 0])),
        ("Godot-rounded face normal", dict(resize, target={"face": dict(face, normal=[0.267, 0.535, 0.802])})),
        ("face normal at the lower tolerance bound", dict(resize, target={"face": dict(face, normal=[0, 0, 0.999])})),
        ("unrounded rect x in the original plane with a rounded normal",
         dict(rect, plane=dict(rect["plane"], normal=[0.267, 0.535, 0.802]), x=[-2, 1, 0])),
        ("stand-alone region target", dict(board, target={"region": region})),
        ("profile region target", dict(board, target={"rect": "r", "region": region})),
        ("face region target", dict(board, target={"face": face, "region": region})),
        ("FitSpec keeps its object contract", dict(board, target={"rect": "r"}, fit={})),
    ]
    for name, op in accepts:
        problem = op_contracts.validate(op)
        check(f"H235 accepts {name}", problem is None, f"got={problem!r}")


def _check_new_contracts(model):
    cut_move = dict(id="move_cut", type="move", cut={"body": "board", "op": "pocket"}, vector=[0, 0, 0])
    board_move = dict(id="move_board", type="move", targets=["board"], vector=[0, 0, 0])
    mirror = dict(id="mirror_plane", type="mirror", targets=["board"], plane={"point": [0, 0, 0]})
    push = dict(id="push_to_face", type="push_pull", target={"rect": "pocket"}, distance=-5, to_face="floor")
    fit = dict(id="fit_face", type="fit", body="source", target_body="target", axis=0, face=2, fit_mode=0)
    prop = dict(id="edit_mode", type="property_edit", body="board", object="Board", property="Label",
                value="new label", mode="replace_fit")
    guide = dict(id="guide", type="guide", point=[0, 10, 20])
    for name, op, expected in [
        ("guide: coordinates must be finite", dict(guide, point=[0, float("inf"), 0]),
         "guide: point must be a list of three finite numbers"),
        ("guide: direction must be unit length", dict(guide, direction=[0, 2, 0]),
         "guide: direction must have length 1"),
        ("delete_guides: takes no payload", dict(id="dg", type="delete_guides", targets=["g"]),
         "delete_guides: unknown field targets"),
        ("move: zero vector refused for a cutter", cut_move, "move: distance is zero"),
        ("move: board move requires targets", {k: v for k, v in board_move.items() if k != "targets"},
         "move: missing targets"),
        ("mirror: plane with no normal refused", mirror, "mirror: plane.normal is required"),
        ("push_pull: to_face that is not a face ref refused", push, "push_pull: to_face must be an object"),
        ("push_pull: zero distance refused", dict(push, distance=0, to_face=None), "push_pull: distance is zero"),
        ("fit: face index refused", fit, "fit: face must be an object"),
        ("fit: unknown axis refused", dict(fit, axis=3, face={"normal": [1, 0, 0], "point": [200, 0, 0]}),
         "fit: axis must be one of 0, 1, 2"),
        ("property_edit: unknown mode refused", prop, "unknown property_edit mode 'replace_fit'"),
        ("property_edit: incomplete expected snapshot refused", dict(prop, mode="value", expected={"value": "old"}),
         "property_edit: expected.expression is required"),
    ]:
        before = tuple(o.Name for o in model.doc.Objects)
        try:
            model.apply(op)
        except OpError as e:
            outcome = str(e), e.about
        else:
            outcome = None
        check(name, outcome == (expected, (op["id"],)) and before == tuple(o.Name for o in model.doc.Objects),
              outcome)
    for name, op in [
        ("move: accepts zero board displacement", board_move),
        ("move: cutter move accepts absent targets", dict(cut_move, vector=[10, 0, 0])),
        ("move: accepts a legacy single assembly copy id", dict(board_move, groups={"old": "new"}, note="saved example")),
        ("push_pull: accepts null to_face and obsolete false flags",
         dict(push, to_face=None, body="", edge_fit=None, resize_stock=False, note="saved example")),
    ]:
        problem = op_contracts.validate(op)
        check(name, problem is None, problem)


def _check_rotation_kind():
    schema = {"probe": {"fields": {"rotation": {"kind": "Rotation"}}}}
    rotation = {"axis": [0, 0, 1], "angle": 90, "center": [3, 5, 7]}

    def validate(value):
        return op_contracts.validate({"id": "probe", "type": "probe", "rotation": value}, schema)

    check("op contracts: Rotation kind: point, unit axis and degree angle accepted", validate(rotation) is None)
    for name, value, problem in [
        ("non-unit axis refused", dict(rotation, axis=[0, 0, 2]), "axis must have length 1"),
        ("infinite angle refused", dict(rotation, angle=float("inf")), "angle must be a finite number"),
        ("NaN angle refused", dict(rotation, angle=float("nan")), "angle must be a finite number"),
        ("missing center refused", {"axis": [0, 0, 1], "angle": 90}, "center is required"),
    ]:
        check(f"op contracts: Rotation kind: {name}", validate(value) == f"probe: rotation.{problem}")

    def place(value):
        return App.Placement(App.Vector(), App.Rotation(App.Vector(*value["axis"]), value["angle"]),
                             App.Vector(*value["center"]))

    start = App.Vector(5, 5, 7)
    end = place(rotation).multVec(start)
    check("op contracts: Rotation kind: FreeCAD uses right-hand degrees about center",
          (end - App.Vector(3, 7, 7)).Length < 1e-9, end)

    mirror = App.Matrix()
    mirror.scale(-1, 1, 1)
    turn_and_shift = App.Placement(App.Vector(11, 13, 17),
                                   App.Rotation(App.Vector(0, 1, 0), 90)).toMatrix()
    for label, matrix, angle in [
        ("mirror flips the angle", mirror, -90),
        ("turn and translation preserve the angle", turn_and_shift, 90),
    ]:
        moved = _transform(rotation, "Rotation", matrix)
        actual = place(moved).multVec(matrix.multVec(start))
        check(f"op contracts: Rotation kind: {label}",
              validate(moved) is None and moved["angle"] == angle and (actual - matrix.multVec(end)).Length < 1e-9,
              (moved, actual))



def _check_moved_plane_transforms():
    turn_z = App.Placement(App.Vector(), App.Rotation(App.Vector(0, 0, 1), 90)).toMatrix()
    mirror_x = App.Matrix()
    mirror_x.scale(-1, 1, 1)

    implicit_rect = {"id": "r_imp", "type": "rect", "size": [140, 90],
                     "plane": {"origin": [13, 24, 31], "normal": [0, 0, 1]}}
    rect_snap = deepcopy(implicit_rect)
    turned_rect, = transform_ops([implicit_rect], turn_z)
    check("T273 moved: implicit rect input unchanged on turn", implicit_rect == rect_snap)
    check("T273 moved: implicit rect carries rotated xdir and validates",
          op_contracts.validate(turned_rect) is None
          and "xdir" in turned_rect["plane"]
          and (App.Vector(*turned_rect["plane"]["xdir"]) - App.Vector(0, 1, 0)).Length < 1e-9,
          turned_rect)
    restored_rect, = transform_ops([turned_rect], turn_z.inverse())
    check("T273 moved: implicit rect inverse restores frame",
          op_contracts.validate(restored_rect) is None
          and (App.Vector(*restored_rect["plane"]["origin"]) - App.Vector(13, 24, 31)).Length < 1e-9
          and (App.Vector(*restored_rect["plane"]["xdir"]) - App.Vector(1, 0, 0)).Length < 1e-9,
          restored_rect)

    mirrored_rect, = transform_ops([implicit_rect], mirror_x)
    check("T273 moved: implicit rect reflection adjusts corner for right-handed frame",
          op_contracts.validate(mirrored_rect) is None
          and mirrored_rect.get("corner") == [0, -90]
          and (App.Vector(*mirrored_rect["plane"]["xdir"]) - App.Vector(-1, 0, 0)).Length < 1e-9,
          mirrored_rect)
    restored_mir_rect, = transform_ops([mirrored_rect], mirror_x.inverse())
    check("T273 moved: implicit rect reflection inverse restores zero corner",
          restored_mir_rect.get("corner") == [0, 0], restored_mir_rect)

    offset_poly = {"id": "p_off", "type": "polygon", "center": [11, 13], "radius": 12, "sides": 5,
                   "plane": {"origin": [43, 35, 80], "normal": [0, 0, 1], "xdir": [1, 0, 0]}}
    poly_snap = deepcopy(offset_poly)
    mirrored_poly, = transform_ops([offset_poly], mirror_x)
    check("T273 moved: offset polygon input unchanged on reflection", offset_poly == poly_snap)
    check("T273 moved: offset polygon flips local Y offset on reflection",
          op_contracts.validate(mirrored_poly) is None
          and mirrored_poly["center"] == [11, -13]
          and (App.Vector(*mirrored_poly["plane"]["xdir"]) - App.Vector(-1, 0, 0)).Length < 1e-9,
          mirrored_poly)
    restored_poly, = transform_ops([mirrored_poly], mirror_x.inverse())
    check("T273 moved: offset polygon inverse restores center and xdir",
          restored_poly["center"] == [11, 13]
          and (App.Vector(*restored_poly["plane"]["xdir"]) - App.Vector(1, 0, 0)).Length < 1e-9,
          restored_poly)

    offset_circle = {"id": "c_off", "type": "circle", "center": [9, 14], "radius": 10,
                     "plane": {"origin": [20, 15, 50], "normal": [0, 0, 1]}}
    mirrored_circle, = transform_ops([offset_circle], mirror_x)
    check("T273 moved: offset circle carries xdir and flips local Y on reflection",
          op_contracts.validate(mirrored_circle) is None
          and mirrored_circle["center"] == [9, -14]
          and (App.Vector(*mirrored_circle["plane"]["xdir"]) - App.Vector(-1, 0, 0)).Length < 1e-9,
          mirrored_circle)

    line_loop = {"id": "l_loop", "type": "line", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]},
                 "end": [10, 0, 0], "outline": [[0, 0, 0], [10, 0, 0], [10, 5, 0], [0, 5, 0]]}
    mirrored_line, = transform_ops([line_loop], mirror_x)
    restored_line, = transform_ops([mirrored_line], mirror_x.inverse())
    check("T273 moved: line outline reverses winding on reflection and restores on inverse",
          op_contracts.validate(mirrored_line) is None
          and mirrored_line["outline"] == [[0.0, 5.0, 0.0], [-10.0, 5.0, 0.0], [-10.0, 0.0, 0.0], [0.0, 0.0, 0.0]]
          and restored_line["outline"] == [[0.0, 0.0, 0.0], [10.0, 0.0, 0.0], [10.0, 5.0, 0.0], [0.0, 5.0, 0.0]],
          (mirrored_line["outline"], restored_line["outline"]))

    rot_op = {"id": "rot_1", "type": "rotate", "targets": ["b1"], "centre": [3, 5, 7], "axis": [0, 0, 1], "angle": 45}
    mirrored_rot, = transform_ops([rot_op], mirror_x)
    restored_rot, = transform_ops([mirrored_rot], mirror_x.inverse())
    check("T273 moved: rotate op flips angle on reflection and restores on inverse",
          op_contracts.validate(mirrored_rot) is None
          and mirrored_rot["angle"] == -45 and restored_rot["angle"] == 45,
          (mirrored_rot, restored_rot))


contracts = op_contracts.collect_contracts()
check("op contracts: every handler in Model.HANDLERS has a contract",
      set(contracts) == Model.HANDLERS,
      (sorted(Model.HANDLERS - contracts.keys()), sorted(contracts.keys() - Model.HANDLERS)))

vector_movements = {
    "[number, number]": {"PlaneLocal"},
    "[number, number, number]": {"Point", "Direction", "UnitDirection"},
    "[[number, number, number]]": {"[Point]", "[Direction]", "[UnitDirection]"},
}
unclassified = [
    (op_type, name, spec.get("movement"))
    for op_type, contract in contracts.items()
    for name, spec in contract["fields"].items()
    if spec["kind"] in vector_movements and spec.get("movement") not in vector_movements[spec["kind"]]
]
check("op contracts: every vector field says how it moves", not unclassified, unclassified)


doc = App.newDocument("OpContractTest")
try:
    m = Model(doc)
    shared = {}
    for op_type, contract in sorted(contracts.items()):
        fields = contract["fields"]
        required = {k for k, v in fields.items() if v.get("required", True)}
        handler_fields = {k for k, v in fields.items() if not (v.get("viewport_only") or v.get("ignored"))}

        # 1. Required-only op succeeds and reads every sent field, none outside contract.fields
        req_op = AuditedDict(_prepare_op(m, f"{op_type}_req", contract, False, shared))
        try:
            m.apply(req_op)
            req_ok = True
            req_err = ""
        except Exception as e:
            req_ok = False
            req_err = repr(e)
        check(f"{op_type}: required-only op succeeds", req_ok, req_err)
        req_read = set(req_op.read_keys()) - {"id", "type"}
        check(f"{op_type}: required-only op reads all worker fields", (required & handler_fields) <= req_read, f"read={sorted(req_read)}")
        check(f"{op_type}: required-only op reads no undocumented fields", req_read <= handler_fields, f"extra={sorted(req_read - handler_fields)}")

        # 2. The full sample reads every field, except metadata the worker ignores.
        full_op = AuditedDict(_prepare_op(m, f"{op_type}_all", contract, True, shared))
        try:
            m.apply(full_op)
            full_ok = True
            full_err = ""
        except Exception as e:
            full_ok = False
            full_err = repr(e)
        check(f"{op_type}: full op succeeds", full_ok, full_err)
        full_read = set(full_op.read_keys()) - {"id", "type"}
        check(f"{op_type}: full op reads exact contract fields", full_read == handler_fields,
              f"read={sorted(full_read)} expected={sorted(handler_fields)}")
        if op_type == "new_board":        # a shape pulled off a board's face into a new component (A49, H286)
            under = _make_board(m, "nb_under")
            rid = _next_tag("nb_on")
            m.apply({"id": rid, "type": "rect", "size": [20.0, 10.0],
                     "plane": {"on": {"body": under, "normal": [0, 0, 1], "point": [10.0, 10.0, 18.0]}}})
            grouped = AuditedDict({"id": _next_tag("nb_group"), "type": "new_board", "target": {"rect": rid},
                                   "distance": 5.0, "body": _next_tag("nb_piece"), "group": _next_tag("nb_g")})
            try:
                m.apply(grouped)
                grouped_err = ""
            except Exception as e:
                grouped_err = repr(e)
            check("new_board: full op with group succeeds and reads it",
                  not grouped_err and "group" in grouped.read_keys(), grouped_err)
            # T345: a separate piece half the way up to another board's underside, its own sample
            above = _make_board(m, "nb_above", origin_x=300.0, origin_z=200.0)
            rid = _next_tag("nb_half")
            m.apply({"id": rid, "type": "rect", "plane": {"origin": [310.0, 10.0, 0.0], "normal": [0, 0, 1]},
                     "size": [20.0, 20.0]})
            shared_op = AuditedDict({"id": _next_tag("nb_share"), "type": "new_board", "target": {"rect": rid},
                                     "distance": 100.0, "body": _next_tag("nb_share_b"),
                                     "to_face": {"body": above, "normal": [0, 0, -1], "point": [350.0, 50.0, 200.0],
                                                 "factor": 0.5}})
            try:
                m.apply(shared_op)
                shared_err = ""
            except Exception as e:
                shared_err = repr(e)
            check("new_board: op with to_face succeeds and reads it",
                  not shared_err and "to_face" in shared_op.read_keys(), shared_err)

        # 3. Missing each required field is rejected
        for req_name in sorted(required):
            bad = _prepare_op(m, f"{op_type}_no_{req_name}", contract, False, shared)
            del bad[req_name]
            rejected = False
            try:
                m.apply(bad)
            except (OpError, KeyError):
                rejected = True
            check(f"{op_type}: missing required field '{req_name}' is rejected", rejected)

        # 4. Min/max constraints: at bound succeeds, beyond bound is rejected
        for fname, spec in sorted(fields.items()):
            is_int = spec.get("kind") == "integer"
            if "min" in spec:
                min_val = int(spec["min"]) if is_int else float(spec["min"])
                at_min = _prepare_op(m, f"{op_type}_at_min_{fname}", contract, False, shared)
                at_min[fname] = min_val
                try:
                    m.apply(at_min)
                    at_ok = True
                except OpError:
                    at_ok = False
                check(f"{op_type}: {fname} == {min_val} (min) is accepted", at_ok)

                below_min = _prepare_op(m, f"{op_type}_below_min_{fname}", contract, False, shared)
                below_min[fname] = min_val - 1 if is_int else min_val * 0.5
                below_rejected = False
                try:
                    m.apply(below_min)
                except OpError:
                    below_rejected = True
                check(f"{op_type}: {fname} < {min_val} (min) is rejected", below_rejected)

            if "max" in spec:
                max_val = int(spec["max"]) if is_int else float(spec["max"])
                at_max = _prepare_op(m, f"{op_type}_at_max_{fname}", contract, False, shared)
                at_max[fname] = max_val
                try:
                    m.apply(at_max)
                    at_max_ok = True
                except OpError:
                    at_max_ok = False
                check(f"{op_type}: {fname} == {max_val} (max) is accepted", at_max_ok)

                above_max = _prepare_op(m, f"{op_type}_above_max_{fname}", contract, False, shared)
                above_max[fname] = max_val + 1 if is_int else max_val * 2.0
                above_rejected = False
                try:
                    m.apply(above_max)
                except OpError:
                    above_rejected = True
                check(f"{op_type}: {fname} > {max_val} (max) is rejected", above_rejected)

        # 5. session.creations yields exactly contract['creates']
        expected_ids = []
        for p in contract.get("creates", []):
            val = _resolve_path(full_op, p)
            if isinstance(val, list):
                expected_ids.extend(val)
            elif val is not None:
                expected_ids.append(val)
        got_ids = [identity for identity, _ in creations(full_op)]
        check(f"{op_type}: creations matches contract.creates", got_ids == expected_ids,
              f"got={got_ids} expected={expected_ids}")

    # 6. H194 runtime validation: all four problems, about=[op_id], and legacy upgrade
    base_circle = {"id": "c_val", "type": "circle", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "radius": 10.0}
    cases = [
        ("missing required field", {k: v for k, v in base_circle.items() if k != "radius"}, "circle: missing radius"),
        ("unknown field", {**base_circle, "rad": 5.0}, "circle: unknown field rad"),
        ("wrong kind (number)", {**base_circle, "radius": "10"}, "circle: radius must be a number"),
        ("wrong kind (bool as number)", {**base_circle, "radius": True}, "circle: radius must be a number"),
        ("wrong kind (list of two numbers)", {**base_circle, "center": [1]}, "circle: center must be a list of two numbers"),
        ("wrong kind (object)", {**base_circle, "plane": "xy"}, "circle: plane must be an object"),
        ("below min", {**base_circle, "radius": 0.0005}, "circle: radius must be at least 0.001"),
    ]
    for label, bad_op, expected_msg in cases:
        check(f"H194 validate ({label})", op_contracts.validate(bad_op) == expected_msg,
              f"got={op_contracts.validate(bad_op)!r}")
        got_err = None
        got_about = None
        try:
            m.apply(bad_op)
        except OpError as e:
            got_err = str(e)
            got_about = e.about
        check(f"H194 Model.apply ({label}) message", got_err == expected_msg, f"got={got_err!r}")
        check(f"H194 Model.apply ({label}) about", got_about == (bad_op["id"],), f"got={got_about!r}")

    # Check order: missing before unknown before kind before min
    multi_bad = {"id": "c_order", "type": "circle", "plane": "bad", "rad": 1}
    check("H194 validate order: missing before unknown/kind",
          op_contracts.validate(multi_bad) == "circle: missing radius")
    multi_bad2 = {"id": "c_order2", "type": "circle", "plane": "bad", "radius": 0, "rad": 1}
    check("H194 validate order: unknown before kind/min",
          op_contracts.validate(multi_bad2) == "circle: unknown field rad")
    multi_bad3 = {"id": "c_order3", "type": "circle", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "radius": "x"}
    check("H194 validate order: kind before min",
          op_contracts.validate(multi_bad3) == "circle: radius must be a number")

    _check_geometry_contracts(m)

    _check_new_contracts(m)
    _check_rotation_kind()
    _check_moved_plane_transforms()
    _check_result_contracts()

    # H385: whole-number floats are accepted and coerced for integer-kind fields; non-whole floats are refused.
    float_fit = {"id": "f_fl", "type": "fit", "body": "b1", "target_body": "b2",
                 "axis": 2.0, "face": {"normal": [0, 0, -1], "point": [0, 0, 20]}, "fit_mode": 1.0}
    check("H385 whole-number float accepted for fit axis/fit_mode", op_contracts.validate(float_fit) is None,
          op_contracts.validate(float_fit))
    coerced_fit = op_contracts.coerce_integers(float_fit)
    check("H385 coerce_integers turns fit axis/fit_mode into Python int",
          type(coerced_fit["axis"]) is int and coerced_fit["axis"] == 2
          and type(coerced_fit["fit_mode"]) is int and coerced_fit["fit_mode"] == 1)

    float_unfit = {"id": "uf_fl", "type": "unfit", "body": "b1", "axis": 2.0, "value": "36 mm"}
    check("H385 whole-number float accepted for unfit axis", op_contracts.validate(float_unfit) is None,
          op_contracts.validate(float_unfit))
    check("H385 coerce_integers turns unfit axis into Python int",
          type(op_contracts.coerce_integers(float_unfit)["axis"]) is int)

    float_nb = {"id": "nb_fl", "type": "new_board", "target": {"rect": "r1"}, "distance": 27.325, "body": "b2",
                "fit": {"target_body": "b1", "face": {"normal": [0, 0, 1], "point": [0, 0, 20]}, "fit_mode": 0.0}}
    check("H385 whole-number float accepted for new_board fit.fit_mode", op_contracts.validate(float_nb) is None,
          op_contracts.validate(float_nb))
    coerced_nb = op_contracts.coerce_integers(float_nb)
    check("H385 coerce_integers converts fit.fit_mode and leaves distance float untouched",
          type(coerced_nb["fit"]["fit_mode"]) is int and coerced_nb["fit"]["fit_mode"] == 0
          and type(coerced_nb["distance"]) is float and coerced_nb["distance"] == 27.325)

    float_poly = {"id": "p_fl", "type": "polygon", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]},
                  "radius": 12.5, "sides": 6.0}
    check("H385 whole-number float accepted for polygon sides", op_contracts.validate(float_poly) is None,
          op_contracts.validate(float_poly))
    coerced_poly = op_contracts.coerce_integers(float_poly)
    check("H385 coerce_integers converts polygon sides and leaves radius float untouched",
          type(coerced_poly["sides"]) is int and coerced_poly["sides"] == 6
          and type(coerced_poly["radius"]) is float and coerced_poly["radius"] == 12.5)

    for label, bad_op, expected_msg in [
        ("fit non-whole axis", {**float_fit, "axis": 1.5}, "fit: axis must be an integer"),
        ("fit non-whole fit_mode", {**float_fit, "fit_mode": 0.5}, "fit: fit_mode must be an integer"),
        ("fit inf axis", {**float_fit, "axis": float("inf")}, "fit: axis must be an integer"),
        ("fit nan fit_mode", {**float_fit, "fit_mode": float("nan")}, "fit: fit_mode must be an integer"),
        ("fit bool axis", {**float_fit, "axis": True}, "fit: axis must be an integer"),
        ("unfit non-whole axis", {**float_unfit, "axis": 2.5}, "unfit: axis must be an integer"),
        ("new_board non-whole fit.fit_mode", {**float_nb, "fit": {**float_nb["fit"], "fit_mode": 0.5}},
         "new_board: fit.fit_mode must be an integer"),
        ("new_board out-of-range fit.fit_mode", {**float_nb, "fit": {**float_nb["fit"], "fit_mode": 5.0}},
         "new_board: fit.fit_mode must be one of 0, 1, 2"),
        ("polygon non-whole sides", {**float_poly, "sides": 6.5}, "polygon: sides must be an integer"),
    ]:
        got = op_contracts.validate(bad_op)
        check(f"H385 rejects {label}", got == expected_msg, f"got={got!r}")

    # Legacy saved op upgraded first, then passes validate and Model.apply
    ba_leg = _make_board(m, "leg_a", origin_x=0.0)
    bb_leg = _make_board(m, "leg_b", origin_x=200.0)
    m.apply({"id": _next_tag("fit_leg"), "type": "fit", "body": ba_leg, "target_body": bb_leg,
             "axis": 0, "face": {"normal": [-1.0, 0.0, 0.0], "point": [200.0, 0.0, 0.0]}, "fit_mode": 0})
    legacy_unfit = {"id": _next_tag("uf_leg"), "type": "property_edit", "mode": "replace_fit",
                    "body": ba_leg, "axis": 0, "value": "150mm"}
    upgraded_unfit, _ = upgrade_op(legacy_unfit)
    check("H194 legacy op upgraded passes validate", op_contracts.validate(upgraded_unfit) is None)
    try:
        m.apply(upgraded_unfit)
        leg_ok = True
        leg_err = ""
    except Exception as e:
        leg_ok = False
        leg_err = repr(e)
    check("H194 legacy op upgraded applies cleanly", leg_ok, leg_err)

    # H199/H200: push_pull refuses body/edge_fit/resize_stock, and Session rejects un-updated files
    for label, bad_pp in [
        ("body", {"id": "bad_b", "type": "push_pull", "target": {"rect": "r_none"}, "distance": 18, "body": "b_none"}),
        ("edge_fit", {"id": "bad_ef", "type": "push_pull", "target": {"face": {"body": ba_leg, "normal": [1, 0, 0], "point": [100, 20, 9]}},
                      "distance": 10, "edge_fit": {"target_body": bb_leg, "face": 0}}),
        ("resize_stock", {"id": "bad_rs", "type": "push_pull", "target": {"face": {"body": ba_leg, "normal": [1, 0, 0], "point": [100, 20, 9]}},
                          "distance": 10, "resize_stock": True}),
    ]:
        refused = False
        try:
            m.apply(bad_pp)
        except OpError:
            refused = True
        check(f"H199 push_pull with {label} refused", refused)
    import tempfile
    with tempfile.TemporaryDirectory(prefix="h199-old-") as td:
        old_p = os.path.join(td, "old.FCStd")
        s_old = Session(old_p, fresh=True)
        s_old.sync([{"id": "r_o", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [100, 50]},
                    {"id": "nb_o", "type": "new_board", "target": {"rect": "r_o"}, "distance": 18, "body": "b_o"}])
        s_old.save()
        s_old.close()
        # Inject an old push_pull+body into NapkinJournal
        import zipfile, xml.etree.ElementTree as ET
        with zipfile.ZipFile(old_p, "r") as zin:
            entries = {n: zin.read(n) for n in zin.namelist()}
        root = ET.fromstring(entries["Document.xml"])
        mmap = root.find("./Properties/Property[@name='Meta']/Map")
        for item in mmap.findall("Item"):
            if item.get("key") == "NapkinJournal":
                j_d = json.loads(item.get("value"))
                j_d["ops"][1]["type"] = "push_pull"
                item.set("value", json.dumps(j_d))
        entries["Document.xml"] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
        with zipfile.ZipFile(old_p, "w", zipfile.ZIP_DEFLATED) as zout:
            for k, v in entries.items():
                zout.writestr(k, v)
        old_err = ""
        try:
            Session(old_p).close()
        except OpError as e:
            old_err = str(e)
        check("H199 opening un-updated file rejects with OLD_FILE_MSG", old_err == OLD_FILE_MSG, old_err)

        # H204: old Meta keys (from update_old_files.META_KEY_RENAMES) are rejected, then open after update_paths
        import update_old_files as uof
        inv_meta = {v: k for k, v in uof.META_KEY_RENAMES.items()}
        h204_p = os.path.join(td, "old_keys.FCStd")
        s_h204 = Session(h204_p, fresh=True)
        s_h204.sync([{"id": "r_h", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [100, 50]},
                     {"id": "nb_h", "type": "new_board", "target": {"rect": "r_h"}, "distance": 18, "body": "b_h"}])
        s_h204.save()
        s_h204.close()
        with zipfile.ZipFile(h204_p, "r") as zin:
            h_entries = {n: zin.read(n) for n in zin.namelist()}
        h_root = ET.fromstring(h_entries["Document.xml"])
        h_mmap = h_root.find("./Properties/Property[@name='Meta']/Map")
        for item in h_mmap.findall("Item"):
            if item.get("key") in inv_meta:
                item.set("key", inv_meta[item.get("key")])
        h_entries["Document.xml"] = ET.tostring(h_root, encoding="utf-8", xml_declaration=True)
        h_csha = uof._compute_content_sha256(h_entries)
        for item in h_mmap.findall("Item"):
            if item.get("key") == "ShopSketchContentSha256":
                item.set("value", h_csha)
        h_entries["Document.xml"] = ET.tostring(h_root, encoding="utf-8", xml_declaration=True)
        with zipfile.ZipFile(h204_p, "w", zipfile.ZIP_DEFLATED) as zout:
            for k, v in h_entries.items():
                zout.writestr(k, v)
        h204_err = ""
        try:
            Session(h204_p).close()
        except OpError as e:
            h204_err = str(e)
        check("H204 opening file with old Meta keys rejects with OLD_FILE_MSG", h204_err == OLD_FILE_MSG, h204_err)
        uof.update_paths([h204_p], out=open(os.devnull, "w"), err=open(os.devnull, "w"))
        s_reopen = Session(h204_p)
        check("H204 updated file opens cleanly with its body",
              s_reopen.rev == 1 and not s_reopen.external and any(getattr(o, "BodyId", None) == "b_h" for o in s_reopen.doc.Objects),
              (s_reopen.rev, s_reopen.external))
        s_reopen.close()

        # H345: a refused (failed) old-format op saved in a journal opens the file and marks just that op failed
        refused_p = os.path.join(td, "refused_legacy.FCStd")
        s_ref = Session(refused_p, fresh=True)
        s_ref.sync([
            {"id": "r_ref", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [100, 50]},
            {"id": "nb_ref", "type": "new_board", "target": {"rect": "r_ref"}, "distance": 18, "body": "b_ref"},
            {"id": "pp_ref", "type": "push_pull", "target": {"rect": "r_ref"}, "distance": 10, "body": "b_bad"},
        ])
        s_ref.save()
        s_ref.close()
        s_ref_open = Session(refused_p)
        try:
            st_ref = s_ref_open.status()
            check("H345 file with refused old-format op opens with its valid body and marks only that op failed",
                  any(getattr(o, "BodyId", None) == "b_ref" for o in s_ref_open.doc.Objects)
                  and len(st_ref) == 3
                  and st_ref[0]["status"] == "ok" and st_ref[1]["status"] == "ok"
                  and st_ref[2]["id"] == "pp_ref" and st_ref[2]["status"] == "failed"
                  and "tools/UPDATE_OLD_FILES.py" in st_ref[2].get("message", ""),
                  st_ref)
            s_ref_open.sync([
                {"id": "r_ref", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [100, 50]},
                {"id": "nb_ref", "type": "new_board", "target": {"rect": "r_ref"}, "distance": 18, "body": "b_ref"},
            ])
            check("H345 dropping the refused old-format op via sync leaves the valid body intact",
                  len(s_ref_open.status()) == 2 and any(getattr(o, "BodyId", None) == "b_ref" for o in s_ref_open.doc.Objects),
                  s_ref_open.status())
        finally:
            s_ref_open.close()

    paths = op_contracts.contract_paths()
    check("H298 contract_paths exposes creates and refers_to only for every op",
          set(paths) == set(contracts)
          and all(set(v) == {"creates", "refers_to"} for v in paths.values()),
          paths.get("rect"))
finally:
    App.closeDocument(doc.Name)

print(f"OP CONTRACTS TESTS: {R[0]} passed, {R[1]} failed", flush=True)
sys.exit(1 if R[1] else 0)
