"""A part file's own history (T410 job 2): the actions that built one part, moved into the part's own frame.

In Napkin Assembly every independent part is its own FreeCAD file (A64), drawn at zero (A47), and placed by the
Assembly's App::Link. Each part file is a normal Napkin model with its own journal (A44, the probe's option B), so it
opens in plain Napkin with its history (A65) and the project's actions can later go straight to the file they shape
(job 3). Until the hidden `.napkin` model goes (job 6) the project's actions are still made there first; this module
works out, from that model, each part's own list of actions:

- which actions: the ones that made the part's features (their `SSOp`/`SSOps`) and the drawings they pushed, and the
  edits that name its board (a property edit, a rename, paint, grain). A move or turn places the part: it belongs to
  the Assembly, not to the part's history; a copy of the board is another Link to the same file.
- in which frame: each action's points and directions were picked in the world, where the board stood just then.
  That pose is worked out back from where it stands now, through the moves and turns after the action, and the
  action is written as if the board stood at zero, which is where the part file draws it (A47).
- what another part's geometry becomes: a drawing on another board's face becomes a drawing on that plane, and a
  pull tied to another board's face (T334) its plain distance, as the first build already kept a tie's value (A63's
  cross-file tie is job 5).

`derive` answers the list, or None with the reason when an action is one it can't move yet (its kind isn't listed in
`KINDS`, or it reaches a board outside the part in a way that has no plain form). The caller replays the list into
the part file's own session and keeps it only when every board comes out as the same solid as in the model, so a
wrong guess here can't change a part file, only leave it without its history (written as before: a copy of the
board's features).
"""
import math
from copy import deepcopy

import FreeCAD as App

V = App.Vector

PLACING = {"move", "rotate"}                 # the Assembly's: where a part stands, not what it is
STRUCTURE = {"make_component", "make_assembly", "ungroup"}   # a file of its own, a group: nothing to replay
DRAWINGS = {"rect", "circle", "polygon"}     # a drawing joins a part's history when an action of the part pushes it
SHAPING = {"new_board", "push_pull", "hole", "fillet", "chamfer", "resize_stock"}
EDITS = {"property_edit", "rename", "set_material", "turn_grain"}
KINDS = PLACING | STRUCTURE | DRAWINGS | SHAPING | EDITS
# Kinds that may name another part's board only to use its geometry (a drawing on its face, a pull tied to it) or that
# belong to the Assembly (hiding): naming the part's board doesn't change it.
REFERENCES = DRAWINGS | {"line", "arc", "curve", "new_board", "push_pull", "hide", "guide", "delete_guides", "hole",
                         "fillet", "chamfer", "resize_stock", "property_edit", "rename", "set_material", "turn_grain"}
# Fields an action may carry and still be moved; any other field that's set means an action this module doesn't
# know how to move yet, so the part keeps no history rather than a wrong one.
FIELDS = {
    "rect": {"plane", "size", "corner", "x"},
    "circle": {"plane", "center", "radius"},
    "polygon": {"plane", "center", "radius", "sides", "x"},
    "new_board": {"target", "distance", "body", "to_face"},
    "push_pull": {"target", "distance", "body", "to_face", "note", "through"},
    "hole": {"face", "center", "diameter", "depth", "depth_type", "cut_type", "cut_diameter", "cut_depth",
             "cut_angle", "preset"},
    "resize_stock": {"target", "distance"},
    "fillet": {"targets", "radius"},
    "chamfer": {"targets", "size", "size2", "kind", "flip"},
    "property_edit": {"body", "object", "property", "value", "expected", "default_unit", "mode"},
    "rename": {"object_id", "label", "kind"},
    "set_material": {"targets", "material"},
    "turn_grain": {"targets"},
    "move": {"targets", "vector", "copy", "new_ids", "note", "selection"},
    "rotate": {"targets", "centre", "axis", "angle", "copy", "new_ids"},
    "make_component": {"body", "name"},
    "make_assembly": {"targets", "name", "new_id", "box"},
    "ungroup": {"targets"},
}
COMMON = {"id", "type", "seq", "label"}
POINTS = {"origin", "point", "center", "centre", "a", "b", "mid", "apex"}
DIRECTIONS = {"normal", "axis", "xdir", "x"}


class CantMove(Exception):
    """An action this module can't move into the part's frame yet: the part is written without its history."""


def _feature_ops(definition):
    """The IDs of the actions that made a Body's features, in no order (SSOp, or SSOps for a hole run's several)."""
    out = set()
    for feat in getattr(definition, "Group", []) or []:
        for oid in (getattr(feat, "SSOps", "") or getattr(feat, "SSOp", "") or "").split(","):
            if oid:
                out.add(oid)
    return out


def _pushed(op):
    """The drawing an action pushes (`target.rect`), or ''."""
    target = op.get("target")
    return target.get("rect", "") if isinstance(target, dict) else ""


def _membership(ops, bids, always):
    """{action ID: the groups the part's boards were in just before it}, read forward through the history: a group
    made of them (or of a group they're in) takes them in, an ungroup of them or of their group lets them go. A group
    they're in now that no action made (`always`) counts throughout."""
    made = {op.get("new_id") for op in ops if op.get("type") == "make_assembly"}
    keep = {g for g in always if g not in made}
    now, out = set(keep), {}
    for op in ops:
        out[op.get("id")] = set(now)
        kind, targets = op.get("type"), _names(op, "targets")
        if kind == "make_assembly" and (bids | now) & targets and isinstance(op.get("new_id"), str):
            now.add(op["new_id"])
        elif kind == "ungroup":
            if bids & targets:
                now = set(keep)
            now -= targets
    return out


def _groups_of(model, unit):
    """The IDs of the groups the part's boards sit in (a move or turn of one moves them)."""
    out = set()
    for _, obj in unit["boards"]:
        try:
            group = model.assembly_of(obj)
            while group is not None:
                gid = getattr(group, "AssemblyId", "")
                if gid:
                    out.add(gid)
                group = model.assembly_of(group)
        except Exception:
            pass
    return out


def _board_names(op):
    """Every ID an action names, wherever it names it (targets, body, cut.body, face refs...)."""
    from session import id_strings
    out = set(id_strings(op))

    def walk(v):
        if isinstance(v, dict):
            for k, x in v.items():
                if k == "body" and isinstance(x, str):
                    out.add(x)
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
    walk(op)
    return out


def _face_body(target):
    """The board a resize's face is on ({face: {body, ...}}), or None."""
    face = target.get("face") if isinstance(target, dict) else None
    return face.get("body") if isinstance(face, dict) else None


def _names(op, key):
    """The board IDs an action lists under `key` (targets, new_ids): strings only (a fillet's targets are edges)."""
    return {v for v in op.get(key) or [] if isinstance(v, str)}


def _turn(op):
    """A placing action's world transform, as a Placement: move by `vector`, or turn by `angle` degrees about
    `axis` through `centre`."""
    if op["type"] == "move":
        return App.Placement(V(*op["vector"]), App.Rotation())
    rot = App.Rotation(V(*op["axis"]), float(op["angle"]))
    c = V(*op["centre"])
    return App.Placement(c - rot.multVec(c), rot)


def _vec3(v):
    return isinstance(v, list) and len(v) == 3 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v)


def _derived_x(n):
    """The in-plane x axis Napkin works out for a plane with no xdir (model.plane_from)."""
    n = V(*n)
    n.normalize()
    x = V(1, 0, 0) if abs(n.z) > 0.9 else V(0, 0, 1).cross(n)
    x = x - n * x.dot(n)
    x.normalize()
    return x


def _round(v):
    return [round(c, 9) + 0.0 for c in v]


class _Mover:
    """Moves one action's geometry from the world into the part's frame: `back` is the inverse of where the board
    stood when the action was made. `bids`: the part's boards; `primary`: the board ID the part file uses for them."""

    def __init__(self, back, bids, primary):
        self.back = back
        self.turned = not back.Rotation.isSame(App.Rotation(), 1e-12)
        self.bids = bids
        self.primary = primary

    def point(self, p):
        return _round(self.back.multVec(V(*p)))

    def direction(self, d):
        return _round(self.back.Rotation.multVec(V(*d)))

    def face(self, ref):
        """A face or edge reference on one of the part's boards, in the part's frame."""
        if ref.get("body") not in self.bids:
            raise CantMove(f"it reaches board '{ref.get('body')}', outside the part")
        out = dict(ref, body=self.primary)
        for k, v in ref.items():
            if k in POINTS and _vec3(v):
                out[k] = self.point(v)
            elif k in DIRECTIONS and _vec3(v):
                out[k] = self.direction(v)
        return out

    def plane(self, spec):
        """A drawing's plane in the part's frame. A plane on another board's face becomes that plane, written out."""
        if "on" in spec:
            on = spec["on"]
            if on.get("body") in self.bids:
                out = dict(spec, on=self.face(on))
                if self.turned or "xdir" in spec:   # x is worked out from the world normal: turned, it's written
                    x = V(*spec["xdir"]) if "xdir" in spec else _derived_x(on["normal"])
                    out["xdir"] = self.direction(list(x))
                return out
            if not (_vec3(on.get("normal")) and _vec3(on.get("point"))):
                raise CantMove("a drawing's face has no plane")
            spec = {"normal": on["normal"], "origin": on["point"], **{k: v for k, v in spec.items() if k == "xdir"}}
        if not (_vec3(spec.get("normal")) and _vec3(spec.get("origin"))):
            raise CantMove("a drawing's plane has no normal or origin")
        out = dict(spec, normal=self.direction(spec["normal"]), origin=self.point(spec["origin"]))
        if self.turned or "xdir" in spec:      # Napkin works x out from the normal: a turned board needs it written
            x = V(*spec["xdir"]) if "xdir" in spec else _derived_x(spec["normal"])
            out["xdir"] = self.direction(list(x))
        return out


def _localize(op, mover, tie_value):
    """`op` written in the part's frame (a new dict), or CantMove."""
    kind = op["type"]
    extra = {k for k, v in op.items() if k not in FIELDS[kind] | COMMON and v not in (None, False, "", [], {})}
    if extra:
        raise CantMove(f"its {', '.join(sorted(extra))} {'isn' if len(extra) == 1 else 'aren'}'t moved into a part yet")
    out = deepcopy(op)
    if kind in DRAWINGS:
        out["plane"] = mover.plane(op["plane"])
        if kind != "rect" and _vec3(op.get("center")):
            out["center"] = mover.point(op["center"])
        if _vec3(op.get("x")):
            out["x"] = mover.direction(op["x"])
        return out
    if kind in ("new_board", "push_pull"):
        if "body" in op and op["body"] in mover.bids:
            out["body"] = mover.primary
        target = op.get("target")
        if isinstance(target, dict) and "rect" not in target:
            if set(target) != {"face"} or not isinstance(target["face"], dict):
                raise CantMove("a push of a drawn region isn't moved into a part yet")
            out["target"] = {"face": mover.face(target["face"])}
        face = op.get("to_face")
        if isinstance(face, dict):
            if face.get("body") in mover.bids:
                out["to_face"] = mover.face(face)
            else:                                   # a tie to another part: its value, as the first build kept it
                value = tie_value(op)
                if value is None:
                    raise CantMove("a tie to another part has no value to keep")
                out.pop("to_face")
                out["distance"] = value
        return out
    if kind == "resize_stock":
        target = op.get("target")
        if not isinstance(target, dict) or not isinstance(target.get("face"), dict):
            raise CantMove("a resize names no face")
        out["target"] = dict(target, face=mover.face(target["face"]))
        return out
    if kind == "hole":
        out["face"] = mover.face(op["face"])
        out["center"] = mover.point(op["center"])
        return out
    if kind in ("fillet", "chamfer"):
        out["targets"] = [mover.face(t) for t in op["targets"]]
        return out
    if kind == "property_edit":
        if op.get("mode") != "value":
            raise CantMove("a formula typed in Properties isn't moved into a part yet (its names are the model's)")
        if str(op.get("property", "")).startswith("Placement") or op.get("tape") or op.get("face"):
            raise CantMove("a position, tape or face reference typed in Properties isn't moved into a part yet")
        out["body"] = mover.primary
        return out
    if kind == "rename":
        out["object_id"] = mover.primary
        return out
    if kind in ("set_material", "turn_grain"):
        out["targets"] = [mover.primary]
        return out
    raise CantMove(f"'{kind}' isn't moved into a part yet")


def _tie_value(definition):
    """A function: the plain distance a tied pull (T334) stands at now, from the feature it made (a Pad's or a
    Pocket's Length, with the pull's sign), or None."""
    def value(op):
        for feat in getattr(definition, "Group", []) or []:
            if getattr(feat, "SSOp", "") != op.get("id") or not hasattr(feat, "Length"):
                continue
            length = float(feat.Length.Value if hasattr(feat.Length, "Value") else feat.Length)
            if op["type"] == "new_board":
                return length
            sign = -1.0 if feat.TypeId in ("PartDesign::Pocket",) else 1.0
            return sign * length
        return None
    return value


def derive(model, applied, unit, placements):
    """(ops, primary board ID, None) for a part, or (None, None, reason) when it can't have its history yet.

    `applied`: the project session's entries (`{"op", "status"}`), in order. `unit`: project_files.plan's entry
    for the part. `placements`: {board ID: where the part, drawn at zero, has to go to be that board now}."""
    if unit.get("group") is not None or unit.get("row") or unit.get("plain") or len(unit.get("bodies") or []) != 1:
        return None, None, "a group, a row, a mirror or a plain solid keeps its features as they are (later job)"
    definition = unit["bodies"][0]
    bids = {bid for bid, _ in unit["boards"]}
    if any(bid not in placements or placements[bid] is None for bid in bids):
        return None, None, "a board's place couldn't be worked out"
    entries = [e for e in applied if e.get("status") == "ok"]
    ops = [e["op"] for e in entries]
    made = _feature_ops(definition)
    by_id = {op.get("id"): op for op in ops}
    # The part's own actions: what made its features, the drawings they pushed, and edits naming its boards
    in_groups = _membership(ops, bids, _groups_of(model, unit))
    groups = set().union(*in_groups.values()) if in_groups else set()
    after_sharing, shared = set(), False
    for op in ops:                                  # from the first copy or component on, the board is a Link
        if not shared and ((op.get("type") in PLACING and op.get("copy") and bids & _names(op, "new_ids"))
                           or (op.get("type") == "make_component" and op.get("body") in bids)):
            shared = True
        if shared:
            after_sharing.add(op.get("id"))
    mine = set()
    for op in ops:
        oid, kind = op.get("id"), op.get("type")
        if oid in made:
            mine.add(oid)
            if _pushed(op):
                mine.add(_pushed(op))
        elif kind == "resize_stock" and _face_body(op.get("target")) in bids:
            mine.add(oid)
        elif kind == "property_edit" and op.get("body") in bids:
            mine.add(oid)
        elif kind == "rename" and op.get("object_id") in bids and op.get("kind", "board") in ("board", "component"):
            if op.get("kind") == "component" or oid not in after_sharing:   # once shared, a board's name is its
                mine.add(oid)                                               # own Link's: the Assembly's
        elif kind in ("set_material", "turn_grain") and bids & _names(op, "targets"):
            mine.add(oid)
        elif kind in PLACING | STRUCTURE and ((bids | groups) & _names(op, "targets") or op.get("body") in bids):
            mine.add(oid)
    if not mine:
        return None, None, "no action in the history made it"
    for op in ops:                                  # an action on the board that isn't in its history changes it in
        oid, kind = op.get("id"), op.get("type")    # a way the part can't follow yet (a cut moved, a step taken
        if oid in mine or kind in REFERENCES:       # back): no history rather than a wrong one
            continue
        if kind == "mirror" and not op.get("replace"):     # a reflected copy beside it: the board itself stays
            continue
        if (bids | groups) & _board_names(op):
            if kind in PLACING and op.get("copy") and bids & _names(op, "new_ids"):
                return None, None, (f"{kind} {oid} copied it from a board since deleted or made unique: a history "
                                    f"from a copy isn't followed yet")
            if kind == "rename" and oid in after_sharing:
                continue
            return None, None, f"{kind} {oid} changes it and isn't moved into a part yet"
    unknown = sorted({by_id[i]["type"] for i in mine if i in by_id and by_id[i]["type"] not in KINDS})
    if unknown:
        return None, None, f"{', '.join(unknown)} isn't moved into a part yet"
    if any(i not in by_id for i in mine):
        return None, None, "an action that made it isn't in the history (made in FreeCAD)"
    for oid in sorted(mine):                        # a move or turn the pose rewind can't follow (a cut moved, a row)
        op = by_id[oid]
        if op["type"] in PLACING:
            extra = {k for k, v in op.items() if k not in FIELDS[op["type"]] | COMMON and v not in (None, False, "", [], {})}
            if extra or (op.get("copy") and not set(op.get("new_ids") or [])):
                return None, None, f"{op['type']} {oid}: its {', '.join(sorted(extra)) or 'copy'} isn't moved into a part yet"
    # Where each board stood before each action: back from where it stands now, through the moves and turns
    pose = {bid: placements[bid] for bid in bids}
    before = {}
    for op in reversed(ops):
        oid = op.get("id")
        targets = _names(op, "targets") | ({op["body"]} if isinstance(op.get("body"), str) else set())
        touched = bids & (targets | _names(op, "new_ids"))
        if in_groups.get(oid, set()) & targets:     # a group the boards were in then moved or turned: they went too
            touched = set(bids)
        moved_group = in_groups.get(oid, set()) & _names(op, "targets")
        if op["type"] in PLACING and (oid in mine or moved_group):
            for bid in _names(op, "new_ids") & bids:
                pose.pop(bid, None)                 # a copy: it didn't stand anywhere before this
            if not op.get("copy"):
                inverse = _turn(op).inverse()
                for bid in touched & set(pose):
                    pose[bid] = inverse.multiply(pose[bid])
            continue
        before[oid] = dict(pose)
    primary = None
    for op in ops:                                  # the board the part's first action made names the part file's
        if op.get("id") in mine and op["type"] == "new_board" and op.get("body") in bids:
            primary = op["body"]
            break
    if primary is None:
        return None, None, "the action that made the board isn't in the history"
    tie_value = _tie_value(definition)
    out = []
    try:
        for op in ops:
            oid = op.get("id")
            if oid not in mine or op["type"] in PLACING | STRUCTURE:
                continue
            frames = before.get(oid, {})
            named = _board_of(op, by_id, bids)
            if named is None:
                named = primary if primary in frames else next(iter(sorted(frames)), None)
            frame = frames.get(named)
            if frame is None:
                raise CantMove(f"where its board stood isn't known ({op['type']} {oid})")
            out.append(_localize(op, _Mover(frame.inverse(), bids, primary), tie_value))
    except CantMove as e:
        return None, None, f"{op['type']} {oid}: {e}"
    return out, primary, None


def _board_of(op, by_id, bids):
    """Which of the part's boards an action was made on (its frame is that board's pose then), or None."""
    kind = op["type"]
    refs = []
    if kind in DRAWINGS:
        on = op.get("plane", {}).get("on") if isinstance(op.get("plane"), dict) else None
        refs = [on.get("body")] if isinstance(on, dict) else []
    elif kind in ("new_board", "push_pull"):
        refs = [op.get("body")]
        target = op.get("target")
        if isinstance(target, dict):
            refs.append(_face_body(target))
            drawing = by_id.get(target.get("rect"))
            if drawing is not None:
                refs.append(_board_of(drawing, by_id, bids))
    elif kind == "hole":
        refs = [op.get("face", {}).get("body")]
    elif kind == "resize_stock":
        refs = [_face_body(op.get("target"))]
    elif kind in ("fillet", "chamfer"):
        refs = [t.get("body") for t in op.get("targets") or []]
    elif kind == "property_edit":
        refs = [op.get("body")]
    elif kind == "rename":
        refs = [op.get("object_id")]
    else:
        refs = sorted(_names(op, "targets"))
    for r in refs:
        if r in bids:
            return r
    return None
