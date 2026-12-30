"""H189: check each collected CONTRACT against handler reads, rejections, and session.creations."""
import os
import sys

import FreeCAD as App

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import OpError
from field_audit import AuditedDict
from model import Model
from copy import deepcopy
from scenario.moved import _transform, transform_ops
import op_contracts
from session import Session, creations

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


def _add_stops(m, op):
    """Stops the edge from (0, 0, 18) to (100, 0, 18) at two actual faces that meet it, with their snap points (H717)."""
    lo = _make_board(m, "stop_lo", origin_x=-80.0, origin_z=18.0)
    hi = _make_board(m, "stop_hi", origin_x=80.0, origin_z=18.0)
    op.update(stop_start=[20.0, 0.0, 18.0], stop_end=[80.0, 0.0, 18.0],
              stop_start_face={"body": lo, "normal": [1, 0, 0], "point": [20, 50, 25]},
              stop_end_face={"body": hi, "normal": [-1, 0, 0], "point": [80, 50, 25]})


def _make_assembly(m, tag):
    """A group of one board, away from the others, for a new piece to join (H850)."""
    aid = _next_tag(tag + "_a")
    m.apply({"id": _next_tag("as"), "type": "make_assembly", "targets": [_make_board(m, tag + "_in", origin_z=400.0)], "new_id": aid})
    return aid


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
    elif op_type == "line" and include_optional:
        # The closing segment starts beyond the edge. The first pick still locates the face.
        bid = _make_board(m, "line")
        op.update(plane={"on": {"body": bid, "normal": [0, 0, 1], "point": [125, 50, 18]}},
                  face_point=[100, 25, 18], end=[100, 25, 18],
                  outline=[[100, 25, 18], [100, 50, 18], [125, 50, 18]])
    elif op_type in ("delete", "make_component"):
        bid = _make_board(m, op_type)
        if "targets" in op:
            op["targets"] = [bid]
        if "body" in op:
            op["body"] = bid
    elif op_type == "make_assembly":
        op["targets"] = [_make_board(m, "asm")]
        op["new_id"] = _next_tag("asm")
        if include_optional:
            op["assembly"] = _next_tag("parent")
            m.apply({"id": _next_tag("as"), "type": "make_assembly", "targets": op["targets"], "new_id": op["assembly"]})
    elif op_type == "ungroup":
        pair = [_make_board(m, "ug"), _make_board(m, "ug")]
        group = _next_tag("ug_asm")
        m.apply({"id": _next_tag("as"), "type": "make_assembly", "targets": pair, "new_id": group})
        op["targets"] = pair[:1]
        if include_optional:            # the whole group, taken apart one level (H878)
            op.update(targets=pair, apart=[group])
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
    elif op_type == "scale":              # H846: a board twice as long from its corner (optional: its own axes, evenly)
        op.update(targets=[_make_board(m, "scaled")], anchor=[0.0, 0.0, 0.0], factors=[2.0, 1.0, 1.0])
        if include_optional:
            op.update(axes=[[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]], factors=[1.5, 1.5, 1.5], features=True)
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
            op.pop("direction", None)     # Custom direction conflicts with to_face; exercised in its own sample below.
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
        op.pop("direction", None)         # Custom direction can't go with a fit: own sample below (I174).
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
            op["outside"] = False         # A board on its own has no outside: 99_outside_edits_*.py covers the rest.
            _add_stops(m, op)
    elif op_type == "change_edges":
        bid = _make_board(m, "edited")
        fid = _next_tag("fl_edit")
        edge = dict(body=bid, a=[0, 0, 18], b=[100, 0, 18])
        m.apply(dict(id=fid, type="fillet", radius=2, targets=[edge]))
        op.update(body=bid, object=m.definition(m.body(bid)).Tip.Name,
                  targets=[edge, dict(body=bid, a=[0, 100, 18], b=[100, 100, 18])])
        if include_optional:
            op["of"] = [fid]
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
        if include_optional:
            op["outside"] = False         # As for a fillet; 99_outside_edits_*.py covers the rest.
            if op_type == "profile_cut":
                _add_stops(m, op)
    elif op_type == "hole":
        bid = _make_board(m, "holed")
        op["face"] = {"body": bid, "normal": [0.0, 0.0, 1.0], "point": [50.0, 50.0, 18.0]}
        op["center"] = [50.0, 50.0, 18.0]
        op["diameter"] = 4.4
        if include_optional:            # a blind countersunk #8
            op.update(outside=False, depth_type="blind", depth=12.0, cut_type="countersink", cut_diameter=8.1, cut_depth=3.0,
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
            op["assembly"] = _make_assembly(m, "lf")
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
        if include_optional:
            op["assembly"] = _make_assembly(m, "sw")
    elif op_type == "edit_drawing":       # H864: a board's rectangle 10 mm longer
        from edit_drawing import drawing_at
        bid = _make_board(m, "redrawn")
        step = m.board(m.body(bid)).definition.Tip.Name
        drawing = drawing_at(m, bid, name=step)["drawing"]
        far = max(p[0] for g in drawing["geometry"] for p in (g["a"], g["b"]))
        stretch = lambda p: [p[0] + 10.0, p[1]] if abs(p[0] - far) < 1e-6 else p
        op.update(body=bid, object=step, plane=drawing["plane"],
                  geometry=[dict(g, a=stretch(g["a"]), b=stretch(g["b"])) for g in drawing["geometry"]])
    elif op_type == "delete_step":        # H867: the cut made on a board just now
        bid = _make_board(m, "stepped")
        cut = _next_tag("ds_c")
        m.apply({"id": cut + "r", "type": "rect", "plane": {"on": {"body": bid, "normal": [0.0, 0.0, 1.0], "point": [5.0, 5.0, 18.0]}}, "size": [5.0, 5.0]})
        m.apply({"id": cut, "type": "push_pull", "target": {"rect": cut + "r"}, "distance": -3.0})
        op.update(body=bid, object=m.board(m.body(bid)).definition.Tip.Name)
        if include_optional:
            op["of"] = [cut]
    elif op_type == "revolve":
        op["kind"] = "sphere"
        op["center"] = [0.0, 0.0, 50.0]
        op["diameter"] = 100.0
        op["body"] = _next_tag("rv_b")
        if include_optional:
            op["assembly"] = _make_assembly(m, "rv")
            op["angle"] = 270.0
            op["normal"] = [0.0, 0.0, 1.0]
            op["profile"] = None
            op["axis"] = None
            op["cut"] = False
            op["into"] = ""
            op["outside"] = False
            op["new_ids"] = []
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

for op_type, contract in sorted(contracts.items()):
    doc = App.newDocument(f"OpContract_{op_type}")
    try:
        m = Model(doc)
        shared = {}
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
        req_read = set(req_op.read_keys()) - {"id", "type", "history_apply"}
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
        full_read = set(full_op.read_keys()) - {"id", "type", "history_apply"}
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
            # I174: custom world-space travel direction on an angled profile
            rid = _next_tag("nb_dir")
            m.apply({"id": rid, "type": "rect",
                     "plane": {"origin": [600.0, 0.0, 0.0], "normal": [0.707107, 0.707107, 0.0]},
                     "size": [20.0, 20.0]})
            dir_op = AuditedDict({"id": _next_tag("nb_dir_b"), "type": "new_board", "target": {"rect": rid},
                                  "distance": 10.0, "body": _next_tag("nb_dir_body"), "direction": [1.0, 0.0, 0.0]})
            try:
                m.apply(dir_op)
                dir_err = ""
            except Exception as e:
                dir_err = repr(e)
            check("new_board: op with direction succeeds and reads it",
                  not dir_err and "direction" in dir_op.read_keys(), dir_err)
        if op_type == "push_pull":        # I174: directional extrusion along a custom world axis
            rid = _next_tag("pp_dir_base")
            bid = _next_tag("pp_dir_b")
            m.apply({"id": rid, "type": "rect",
                     "plane": {"origin": [700.0, 0.0, 0.0], "normal": [0.707107, 0.707107, 0.0]},
                     "size": [40.0, 40.0]})
            m.apply({"id": _next_tag("nb_pp_dir"), "type": "new_board", "target": {"rect": rid},
                     "distance": 20.0, "body": bid})
            dir_pp = AuditedDict({"id": _next_tag("pp_dir"), "type": "push_pull",
                                  "target": {"face": {"body": bid, "normal": [0.707107, 0.707107, 0.0],
                                                      "point": [700.0 + 14.142, 14.142, 20.0]}},
                                  "distance": 10.0, "direction": [1.0, 0.0, 0.0]})
            try:
                m.apply(dir_pp)
                dir_pp_err = ""
            except Exception as e:
                dir_pp_err = repr(e)
            check("push_pull: op with direction succeeds and reads it",
                  not dir_pp_err and "direction" in dir_pp.read_keys(), dir_pp_err)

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
    finally:
        App.closeDocument(doc.Name)

def _check_worker_discovery():
    import marshal
    import tempfile
    from pathlib import Path
    import model as model_mod

    # 1. Real worker folder: quick scan matches parsing every file (same contracts, same mixins, same order)
    quick_contracts, quick_mixins = op_contracts._scan_worker(op_contracts.WORKER_DIR, parse_all=False)
    full_contracts, full_mixins = op_contracts._scan_worker(op_contracts.WORKER_DIR, parse_all=True)
    check("H909 discovery: quick scan matches full AST scan on real worker contracts",
          quick_contracts == full_contracts,
          (sorted(set(quick_contracts) ^ set(full_contracts)),))
    check("H909 discovery: quick scan matches full AST scan on real worker mixins and order",
          quick_mixins == full_mixins, (quick_mixins, full_mixins))
    loaded_mixins = [(cls.__module__, cls.__name__) for cls in model_mod.action_mixins()]
    check("H909 discovery: model.action_mixins() returns those exact classes in the same order",
          loaded_mixins == full_mixins and [(cls.__module__, cls.__name__) for cls in Model.__bases__] == full_mixins,
          loaded_mixins)

    # Confirm the text pre-filter actually skips non-action files in the real worker folder
    non_test = [n for n in sorted(os.listdir(op_contracts.WORKER_DIR))
                if n.endswith(".py") and not n.startswith("test_")]
    parsed_names = [n for n in non_test
                    if op_contracts._might_hold_actions(n, (op_contracts.WORKER_DIR / n).read_text(encoding="utf-8"))]
    check("H909 discovery: text pre-filter skips non-action worker files",
          len(parsed_names) < len(non_test)
          and "session.py" not in parsed_names and "common.py" not in parsed_names and "export.py" not in parsed_names
          and "model.py" in parsed_names,
          f"parsed {len(parsed_names)}/{len(non_test)}")

    # 2. Single-pass sharing: calling action_mixins + collect_contracts + discover_mixins scans worker/ once
    orig_scan = op_contracts._scan_worker
    orig_cache = op_contracts._SCAN_CACHE
    calls = []

    def counting_scan(*args, **kwargs):
        calls.append(args)
        return orig_scan(*args, **kwargs)

    op_contracts._SCAN_CACHE = None
    op_contracts._scan_worker = counting_scan
    try:
        m1 = model_mod.action_mixins()
        c1 = op_contracts.collect_contracts()
        d1 = op_contracts.discover_mixins()
        check("H909 discovery: action_mixins and collect_contracts share one scan",
              len(calls) == 1 and len(m1) == len(full_mixins) and c1 == full_contracts and d1 == full_mixins,
              f"calls={len(calls)}")
    finally:
        op_contracts._scan_worker = orig_scan
        op_contracts._SCAN_CACHE = orig_cache

    # 3. Oddly written classes in a test folder passed as worker_dir
    with tempfile.TemporaryDirectory(prefix="h909-discovery-") as td:
        root = Path(td)
        (root / "_h909_a.py").write_text(
            "CONTRACT = {'type': 'from_indirect', 'fields': {}}\n"
            "class _Root:\n"
            "    pass\n"
            "class _Mid(_Root):\n"
            "    pass\n"
            "class IndirectActions(_Mid):\n"
            "    def op_from_indirect(self, op):\n"
            "        return []\n",
            encoding="utf-8",
        )
        (root / "_h909_b.py").write_text(
            "from _h909_a import _Mid as ImportedBase\n"
            "LocalAlias = ImportedBase\n"
            "CONTRACTS = [{'type': 'from_alias_1', 'fields': {}}, {'type': 'from_alias_2', 'fields': {}}]\n"
            "def _keep(cls):\n"
            "    return cls\n"
            "class AliasedBaseActions(LocalAlias):\n"
            "    def op_from_alias_1(self, op):\n"
            "        return []\n"
            "@_keep\n"
            "class DecoratedActions(\n"
            "    ImportedBase,\n"
            "):\n"
            "    def op_from_alias_2(self, op):\n"
            "        return []\n",
            encoding="utf-8",
        )
        (root / "_h909_c.py").write_text(
            "class Actions:\n"
            "    def op_bare(self, op):\n"
            "        return []\n"
            "class \\\n"
            "    SplitActions:\n"
            "    def op_split(self, op):\n"
            "        return []\n",
            encoding="utf-8",
        )
        (root / "_h909_d_false_pos.py").write_text(
            '"""\nclass GhostActions:\n    pass\n"""\n'
            "CONTRACT = {'type': 'must_not_appear', 'fields': {}}\n"
            "def _helper():\n"
            "    class InnerActions:\n"
            "        pass\n"
            "    return InnerActions\n",
            encoding="utf-8",
        )
        (root / "_h909_e_plain.py").write_text(
            "CONTRACT = {'type': 'plain_ignored', 'fields': {}}\n"
            "def helper():\n"
            "    return 1\n",
            encoding="utf-8",
        )
        (root / "model.py").write_text(
            "CONTRACTS = [{'type': 'from_model', 'fields': {}}]\n",
            encoding="utf-8",
        )
        (root / "test_h909_skip.py").write_text(
            "CONTRACT = {'type': 'from_test', 'fields': {}}\n"
            "class IgnoredTestActions:\n"
            "    pass\n",
            encoding="utf-8",
        )

        # False-positive file passes the looser text filter, then AST excludes it
        fp_text = (root / "_h909_d_false_pos.py").read_text(encoding="utf-8")
        check("H909 discovery: text pre-filter is looser than AST parse",
              op_contracts._might_hold_actions("_h909_d_false_pos.py", fp_text))

        got_c, got_m = op_contracts.discover_worker(root)
        all_c, all_m = op_contracts._scan_worker(root, parse_all=True)
        expected_mixins = [
            ("_h909_a", "IndirectActions"),
            ("_h909_b", "AliasedBaseActions"),
            ("_h909_b", "DecoratedActions"),
            ("_h909_c", "Actions"),
            ("_h909_c", "SplitActions"),
        ]
        check("H909 discovery: odd classes (indirect base, alias, decorated, multiline, bare, split) match full scan and order",
              got_c == all_c and got_m == all_m and got_m == expected_mixins
              and set(got_c) == {"from_indirect", "from_alias_1", "from_alias_2", "from_model"},
              (got_m, sorted(got_c)))

        # Importing those mixins through model.action_mixins(worker_dir) preserves order and checks duplicates
        sys.path.insert(0, str(root))
        try:
            loaded = model_mod.action_mixins(root)
            check("H909 discovery: model.action_mixins(worker_dir) loads classes in exact order",
                  [(c.__module__, c.__name__) for c in loaded] == expected_mixins,
                  [(c.__module__, c.__name__) for c in loaded])
            (root / "_h909_z_dup.py").write_text(
                "class DupAttrActions:\n"
                "    def op_bare(self, op):\n"
                "        return []\n",
                encoding="utf-8",
            )
            dup_attr_err = ""
            try:
                model_mod.action_mixins(root)
            except ImportError as exc:
                dup_attr_err = str(exc)
            check("H909 discovery: duplicate method across mixins still raises ImportError",
                  "op_bare" in dup_attr_err, dup_attr_err)
        finally:
            sys.path.remove(str(root))
            for mod_name in ("_h909_a", "_h909_b", "_h909_c", "_h909_z_dup"):
                sys.modules.pop(mod_name, None)

    # 4. Error cases: missing type, duplicate type (across files and in model.py), missing folder
    for label, files, needle in [
        ("missing type in action file",
         {"a.py": "CONTRACT = {'fields': {}}\nclass MissingTypeActions:\n    pass\n"},
         "CONTRACT missing 'type'"),
        ("missing type in model.py",
         {"model.py": "CONTRACTS = [{'fields': {}}]\n"},
         "CONTRACT missing 'type'"),
        ("duplicate type across files",
         {"a.py": "CONTRACT = {'type': 'dup', 'fields': {}}\nclass OneActions:\n    pass\n",
          "b.py": "CONTRACT = {'type': 'dup', 'fields': {}}\nclass TwoActions:\n    pass\n"},
         "duplicate CONTRACT for op type 'dup'"),
        ("duplicate type with model.py",
         {"a.py": "CONTRACT = {'type': 'dup_m', 'fields': {}}\nclass OneActions:\n    pass\n",
          "model.py": "CONTRACTS = [{'type': 'dup_m', 'fields': {}}]\n"},
         "duplicate CONTRACT for op type 'dup_m'"),
    ]:
        with tempfile.TemporaryDirectory(prefix="h909-err-") as td:
            for fname, body in files.items():
                (Path(td) / fname).write_text(body, encoding="utf-8")
            err = ""
            try:
                op_contracts.collect_contracts(td)
            except ValueError as exc:
                err = str(exc)
            check(f"H909 discovery: {label} raises ValueError", needle in err, err)

    check("H909 discovery: missing worker_dir returns empty contracts and mixins",
          op_contracts.discover_worker(Path("/nonexistent/h909-worker-dir")) == ({}, []))

    # 5. ready_made() still takes precedence for the web build when NAPKIN_READY_MADE is set
    with tempfile.TemporaryDirectory(prefix="h909-ready-") as td:
        ready_path = Path(td) / "ready.marshal"
        with open(ready_path, "wb") as f:
            marshal.dump({"contracts": {"stub_op": {"type": "stub_op", "fields": {}}},
                          "mixins": [["stub_mod", "StubActions"]]}, f)
        prev_env = os.environ.get("NAPKIN_READY_MADE")
        os.environ["NAPKIN_READY_MADE"] = str(ready_path)
        try:
            check("H909 discovery: ready_made() still serves contracts and mixins for the web",
                  op_contracts.collect_contracts() == {"stub_op": {"type": "stub_op", "fields": {}}}
                  and op_contracts.discover_mixins() == [("stub_mod", "StubActions")])
        finally:
            if prev_env is None:
                os.environ.pop("NAPKIN_READY_MADE", None)
            else:
                os.environ["NAPKIN_READY_MADE"] = prev_env


_check_rotation_kind()
_check_moved_plane_transforms()
_check_worker_discovery()
check("op contracts: op_refs reads sweep path list, loft sections, revolve drawings/region, and region lines",
      op_contracts.op_refs({"id": "sw1", "type": "sweep", "profile": {"rect": "c1"}, "path": ["div"]}) == ["c1", "div"]
      and op_contracts.op_refs({"id": "lf1", "type": "loft", "sections": [{"rect": "r1"}, {"face": {"body": "b1"}}]}) == ["r1", "b1"]
      and op_contracts.op_refs({"id": "rv1", "type": "revolve", "profile": {"drawing": ["l1", "l2"]}}) == ["l1", "l2"]
      and op_contracts.op_refs({"id": "rv2", "type": "revolve", "profile": {"region": {"lines": ["l3"]}}}) == ["l3"]
      and op_contracts.op_refs({"id": "nb1", "type": "new_board", "target": {"rect": "r1", "region": {"lines": ["div"]}}}) == ["r1", "div"])
import tempfile
with tempfile.TemporaryDirectory(prefix="h841-refused-") as td:
    # A refused (failed) op saved in a journal is dropped on reopen while keeping the valid body intact.
    refused_p = os.path.join(td, "refused_op.FCStd")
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
        check("file with a refused op reopens with only the successful ops and its valid body",
              any(getattr(o, "BodyId", None) == "b_ref" for o in s_ref_open.doc.Objects)
              and len(st_ref) == 2
              and st_ref[0]["status"] == "ok" and st_ref[1]["status"] == "ok",
              st_ref)
    finally:
        s_ref_open.close()

print(f"OP CONTRACTS TESTS: {R[0]} passed, {R[1]} failed", flush=True)
sys.exit(1 if R[1] else 0)
