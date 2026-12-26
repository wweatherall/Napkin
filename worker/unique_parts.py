"""Properties' "Unique parts" (T565): what was done to one board alone in a row, a group or a mirrored pair.

`sections` gives a line for each action on each board: what it is, on which board, its size, and the lines that light it
up in the model (`show`). A size typed there is a `property_edit` of `unique.<size>` on the FreeCAD feature: the row's
one-copy edits come off and go back on as they do when the row itself changes (outside.py `outside_edits_lifted`), this
one at its new size (`resize`), so every kind is made by its own action and refuses in its own words."""
import math

import FreeCAD as App

from board_kinds import mirror_chain, outside_features, parent_placement
from common import Frame, OpError, Part, TOL, V, board_label, unit
from outside import PIPES, PROFILES, is_outside_edit

PREFIX = "unique."
SIZES = {"radius": "Radius", "size": "Size", "size2": "Size 2", "width": "Width", "depth": "Depth", "diameter": "Diameter",
         "cut_diameter": "Head diameter", "cut_angle": "Head angle", "cut_depth": "Head depth", "distance": "Depth",
         "angle": "Angle"}
KEEPS_SPINE = ("PartDesign::Fillet", "PartDesign::Chamfer", "Part::Fillet", "Part::Chamfer")


def sizes(rec):
    """The sizes a person can type for a read edit (`_read_edit`): [(its name in the action, label, value, unit)]."""
    kind = rec["type"]
    skip = set()
    if kind == "hole":
        skip = {"cut_angle"} if rec.get("cut_type") == "counterbore" else {"cut_depth"}
        if rec.get("cut_type", "plain") == "plain":
            skip = {"cut_diameter", "cut_angle", "cut_depth"}
        if rec.get("depth_type") != "blind":
            skip.add("depth")
    elif kind == "chamfer" and rec.get("kind", "equal") not in ("distances", "angle"):
        skip = {"size2"}
    out = []
    for name, label in SIZES.items():
        if name in skip or not isinstance(rec.get(name), (int, float)):
            continue
        degrees = name in ("cut_angle", "angle") or name == "size2" and rec.get("kind") == "angle"
        if name == "distance" and not rec["cut"]:
            label = "Length"
        out.append((name, "Angle" if name == "size2" and degrees else label, abs(float(rec[name])), "deg" if degrees else "mm"))
    return out


def title(rec):
    kind = rec["type"]
    if kind in PROFILES:
        return ((rec.get("profile") or {}).get("name") or "profile").replace("_", " ").capitalize()
    if kind == "hole":
        return {"countersink": "Countersunk hole", "counterbore": "Counterbored hole"}.get(rec.get("cut_type"), "Hole")
    if kind == "push_pull":
        return "Cut" if rec["cut"] else "Pull"
    if kind == "revolve":
        return "Revolve cut" if rec.get("cut") else "Revolve"
    return kind.capitalize()


def _shown(value, unit_):
    return "%.12g %s" % (value, "°" if unit_ == "deg" else "mm")


# ---------- the lines that light one up: [a, b, a, b, ...] in world mm ----------

def _segments(edges):
    out = []
    for edge in edges:
        if getattr(edge, "Degenerated", False):
            continue
        straight = edge.Curve.TypeId in ("Part::GeomLine", "Part::GeomLineSegment")
        points = [v.Point for v in edge.Vertexes] if straight else edge.discretize(Deflection=0.2)
        for a, b in zip(points, points[1:]):
            out += [a, b]
    return out


def _placed(lines, matrix):
    return [matrix.multVec(p) for p in lines]


def _edit_lines(model, feat, rec, board):
    """Where an edit is: the edges it's on, a hole's rim, or a pushed face where it was and where it is now."""
    if feat.TypeId in (*KEEPS_SPINE, *PIPES):
        if feat.TypeId in PIPES:
            shape, names = feat.Spine[0].Shape, feat.Spine[1]
        elif feat.TypeId.startswith("PartDesign::"):
            shape, names = feat.Base[0].Shape, [n.replace("?", "") for n in feat.Base[1]]
        else:
            shape, names = Part.getShape(feat.Base), [f"Edge{e[0]}" for e in feat.Edges]
        return _placed(_segments(shape.getElement(n) for n in names), model.outside_edit_frame(feat))
    place = model.copy_frame(board).back()
    if "spun" in rec:
        lines = _segments(e for f in rec["spun"] for e in f.Edges)
    elif "edges" in rec:
        lines = [p for edge in rec["edges"] for p in edge]
    elif "held" in rec:
        rim = _segments(rec["held"].Edges)
        lines = rim + [p + unit(rec["normal"]) * rec["distance"] for p in rim]
    else:
        lines = _segments([Part.Circle(rec["at"], rec["normal"], rec["diameter"] / 2).toShape()])
    return [place.pt(p) for p in lines]


def _pushed_lines(sketch, along, frame):
    rim = _segments(sketch.Shape.Edges)
    return _placed(rim + [p + along for p in rim], frame)


# ---------- the list ----------

def sections(values, names, boards):
    """A section for each action done to one of `boards` alone. `values`: the panel's PanelValues."""
    model, out = values.model, []
    marked = [o for o in model.doc.Objects if getattr(o, "SSOutsideTarget", "")]
    stacks, seen = [], set()
    for board in boards:
        scope = model.outside_scope(board)
        if scope is not None and scope.Name not in seen:
            seen.add(scope.Name)
            stacks += [f for f in outside_features(scope) if not getattr(f, "SSOutsideTarget", "") and hasattr(f, "Tool")]
    for board in boards:
        name = _board_name(model, names, board)
        mine = {}
        for feat in marked:
            if feat.SSOutsideTarget != board.BodyId:
                continue
            if is_outside_edit(feat):
                mine.setdefault(feat.SSOp, []).append(feat)
            else:
                out.append(_drawn(values, feat, board, name, len(out) + 1))
        for feats in mine.values():
            out.append(_edited(values, feats, board, name, len(out) + 1))
    for feat in stacks:
        out += _stacked(values, feat, boards, names, len(out) + 1)
    return out


def _board_name(model, names, board):
    """Copies answer to one name, so each has its number among them: Rail 3. A board never named is Board 3."""
    given = names.given_name(board)
    if not given:
        return board_label(board.BodyId)
    copies = {bid: names.given_name(o) for bid, o in model.bodies().items() if model.definition(o) == model.definition(board)}
    if list(copies.values()).count(given) < 2:
        return given
    return f"{given} {list(copies).index(board.BodyId) + 1}"


def _section(number, what, name, board, note, fields, lines, summary="", summary_mm=()):
    return dict(key=f"unique{number}", group="Unique parts", title=f"{what} on {name}", note=note, fold=True,
                summary=summary, summary_mm=list(summary_mm), fields=fields, affected=[board.BodyId],
                show=[[round(c, 4) for c in p] for p in lines])


def _brief(fields):
    lengths = [f["value"] for f in fields if f["unit"] == "mm"]
    return " × ".join("{%d}" % i for i in range(len(lengths))), lengths


def _edited(values, feats, board, name, number):
    from object_properties import _face_word
    model = values.model
    recs = [model._read_edit(f, board) for f in feats]
    rec = recs[0]
    fixed = "through the board" if rec.get("through") else "up to a face" if rec.get("to_face") else ""
    fields = []
    for size, label, value, unit_ in sizes(rec):
        edit = None if fixed else dict(object=feats[0].Name, property=PREFIX + size, template="{}",
                                       expected=dict(value=_shown(value, unit_), expression=""))
        fields.append(values.field(f"unique{number}.{size}", label, value, unit=unit_, calculated=bool(fixed),
                                   source=fixed, edit=edit))
    if "spun" in rec:
        feat = feats[0]
        sk = feat.Profile[0] if feat.TypeId.startswith("PartDesign::") else model.plain_tool(feat.Tool).Source
        fields = values.spin_sizes(sk, f"unique{number}") + fields
        note = "round its centre line"
    elif "edges" in rec:
        count = sum(len(r["edges"]) for r in recs)
        note = "part of an edge" if rec.get("stopped") else f"{count} edge" + ("" if count == 1 else "s")
    else:
        note = f"on the {_face_word(model.copy_frame(board).back().dir(rec['normal']))} face"
    lines = [p for f, r in zip(feats, recs) for p in _edit_lines(model, f, r, board)]
    # a hole or a cut is named by its first size; the others are inside
    summary, summary_mm = _brief(fields[:1] if rec["type"] == "hole" else fields)
    return _section(number, title(rec), name, board, note, fields, lines, summary, summary_mm)


def _drawn(values, feat, board, name, number):
    """A cut or pull after a row's pattern: a Pocket or Pad, edited as the board's own are."""
    section = values.drawn(feat, f"unique{number}")
    cut = feat.TypeId == "PartDesign::Pocket"
    sketch = feat.Profile[0]
    along = sketch.Placement.Rotation.multVec(V(0, 0, 1)) * (feat.Length.Value * (1 if bool(feat.Reversed) == cut else -1))
    lines = _pushed_lines(sketch, along, values.model.outside_edit_frame(feat))
    return _section(number, "Cut" if cut else "Pull", name, board, section["note"], section["fields"], lines,
                    section["summary"], section["summary_mm"])


def push_tool(feat):
    """The sketch pushed along by a cut or pull on top of a component or Draft row, or None for a trim or a subtract."""
    tool = getattr(feat, "Tool", None)
    while tool is not None and tool.TypeId == "Part::Mirroring":
        tool = tool.Source
    return tool if tool is not None and tool.TypeId == "Part::Extrusion" else None


def _stacked(values, feat, boards, names, number):
    """What a Part::Cut or Part::Fuse on top of a row did, on each board it reached. One that reached every board of the
    row is not one board's own."""
    model = values.model
    reached = [(board, shape) for board in boards if (shape := _reach(model, feat, board)) is not None]
    if len(reached) > 1 and len(reached) == len(boards):
        return []
    push, out = push_tool(feat), []
    for board, shape in reached:
        at = number + len(out)
        name, cut = _board_name(model, names, board), feat.TypeId == "Part::Cut"
        if push is None:
            by = feat.Label.partition(" by ")[2]
            out.append(_section(at, "Trim" if by else "Subtract", name, board, f"by {by}" if by else "", [],
                                _segments(shape.Edges)))
            continue
        field = values.field(f"unique{at}.depth", "Depth" if cut else "Length", push.LengthFwd.Value, push, "LengthFwd")
        out.append(_section(at, "Cut" if cut else "Pull", name, board, "", [field], _segments(shape.Edges), *_brief([field])))
    return out


def _reach(model, feat, board):
    """What of `feat`'s tool is on `board` (in world mm), or None."""
    if model.outside_scope(board) != feat.SSOutsideScope:
        return None
    tool = Part.getShape(feat.Tool).copy()
    tool.transformShape(parent_placement(feat).toMatrix())
    ref = model.board(board)
    solid = ref.upstream_shape() if feat.TypeId == "Part::Cut" else ref.world_shape()
    if solid.isNull() or not tool.BoundBox.intersect(solid.BoundBox):
        return None
    shared = tool.common(solid)
    return shared if shared.Volume > 1e-3 else None


# ---------- a size typed in the list ----------

def resize(model, op):
    """`unique.<size>` of a one-copy edit: its lifted record takes the size, and `outside_edits_lifted` makes it again."""
    from length_input import evaluate
    lifted = [r for r in model.lifted_edits if r["feature"] == op["object"]]
    if not lifted:
        raise OpError("The feature no longer belongs to this piece", about=[op["body"]])
    first = lifted[0]
    name = op["property"][len(PREFIX):]
    now = next((s for s in sizes(first) if s[0] == name), None)
    if now is None or first.get("through") or first.get("to_face"):
        raise OpError("This property is read-only", about=[op["body"]])
    if op.get("mode") != "value" or op.get("tape") is not None:
        raise OpError("A unique part takes a plain size, not a formula or a tape measurement", about=[op["body"]])
    _, _, value, unit_ = now
    from object_properties import _same_shown
    expected = op.get("expected")
    if expected is not None and not _same_shown(expected, dict(value=_shown(value, unit_), expression="")):
        raise OpError("This changed in FreeCAD; the panel now shows its value", about=[op["body"]])
    text = str(op["value"]).strip()
    if unit_ == "deg":
        try:
            new = float(text.replace("°", "").removesuffix("deg"))
        except ValueError:
            raise OpError("Enter an angle in degrees", about=[op["body"]]) from None
        if not (math.isfinite(new) and 0.0 < new < 180.0 or name == "angle" and 0.0 < new <= 360.0):
            raise OpError("Enter an angle above zero", about=[op["body"]])
    else:
        try:
            new = evaluate(text, op.get("default_unit") or "mm")
        except ValueError as exc:
            raise OpError(str(exc), about=[op["body"]]) from None
        if new < TOL:
            raise OpError("Enter a size above zero", about=[op["body"]])
    for rec in model.lifted_edits:
        if (rec["id"], rec["body"]) == (first["id"], first["body"]):
            rec[name] = math.copysign(new, rec[name])
    return list(model.bodies())


def one_board_feature(model, name):
    """The cut or pull on one board of a row that the object `name` is, or is the drawing or tool of; or None."""
    obj = model.doc.getObject(name)
    if obj is None:
        return None
    if obj.TypeId == "Sketcher::SketchObject" and any(f.TypeId == "Part::Revolution" for f in obj.InList):
        return next((f for f in model.doc.Objects if getattr(f, "SSOutsideTarget", "") and
                     f.TypeId in ("Part::Cut", "Part::Fuse") and model.plain_tool(f.Tool) in obj.InList), None)
    return next((f for f in (obj, *obj.InList) if getattr(f, "SSOutsideTarget", "") or push_tool(f) == obj), None)


def others(model, feat):
    """{BodyId: volume} of the boards a one-board cut or pull isn't on, for `check_others`."""
    on = getattr(feat, "SSOutsideTarget", "")
    return {bid: model.world_shape(o).Volume for bid, o in model.bodies().items()
            if bid != on and (on or _reach(model, feat, o) is None)}


def check_others(model, before):
    """A deeper cut must not reach the next board."""
    model.doc.recompute()
    for bid, volume in before.items():
        if abs(model.world_shape(model.body(bid)).Volume - volume) > 1e-2:
            raise OpError("that size would change another board in the row", about=[bid])
