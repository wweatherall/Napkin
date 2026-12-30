"""A FreeCAD save read back as Napkin's own actions (H639, T413, A69-A71).

When FreeCAD saves an open Napkin model, `come_back(session, kept, edited)` replays the actions the file's journal
holds into a scratch session (Napkin's last version), diffs the saved document against it object by object (by name),
and turns each change into ops Napkin already has: Pad Length / Radius / a sketch datum -> property_edit, a body
renamed -> rename, a board moved -> move, a pocket on a plain rectangle -> rect + push_pull, a Hole -> hole, a Fillet
-> fillet (edges by their ends), a deleted feature -> its ops taken out. It then rebuilds the model from the journal
with those ops added and checks every board against FreeCAD's solid. Anything with no Napkin action, anything it can't
read or any board that doesn't match gives None: the caller keeps the whole save as FreeCAD's (A71).

Proven on eleven edits in probes/H637-freecad-edits-back (come_back.py there).
Entry points: come_back(), diff(), translate()."""
import re
import secrets
from copy import deepcopy

import FreeCAD as App

from common import TOL, is_flat, unit

V = App.Vector
SKIP = {"Shape", "ExpressionEngine", "Label2", "Visibility", "_ElementMapVersion", "AddSubShape", "PreviewShape",
        "SuppressedShape", "InternalShape", "ShapeMaterial", "_GroupTouched", "_ExternalGeoVersion", "ExternalGeo",
        "Geometry", "Constraints", "Group", "Tip", "Origin", "OutList", "FullyConstrained", "ElementMap",
        "AttacherEngine"}
OP_PREFIXES = {"property_edit": "pr", "rename": "rn", "move": "mv", "rect": "r", "push_pull": "pp", "hole": "hl",
               "fillet": "fl", "chamfer": "ch", "delete": "del", "new_board": "nb", "body": "b", "untie": "ut"}
LENGTH_PROPS = ("Length", "Radius", "Size", "Depth", "Diameter")
PROP_WORDS = {"Length": "length", "Radius": "radius", "Size": "size", "Depth": "depth",
              "Diameter": "diameter", "Label": "name", "Placement": "position"}
META_PROPS = {"SSOp", "SSOps", "SSRole", "BodyId", "RectId", "SSHidden", "SSMaterial", "SSGrain", "SSTies", "SSSits"}


def norm(v):
    if isinstance(v, App.DocumentObject):
        return v.Name
    if isinstance(v, (list, tuple)):
        return tuple(norm(x) for x in v)
    if isinstance(v, App.Placement):
        return tuple(round(x, 6) for x in (*v.Base, *v.Rotation.Q))
    if isinstance(v, App.Vector):
        return tuple(round(x, 6) for x in v)
    if hasattr(v, "Value") and hasattr(v, "Unit"):
        return round(v.Value, 6)
    if isinstance(v, float):
        return round(v, 6)
    return v if isinstance(v, (int, str, bool, type(None))) else type(v).__name__   # a Proxy: its class, not its address


def snapshot(doc):
    out = {}
    for o in doc.Objects:
        if o.TypeId.startswith("TechDraw::"):       # the Plans page isn't the model: it's carried whole (H842)
            continue
        props = {}
        for p in o.PropertiesList:
            if p in SKIP:
                continue
            try:
                props[p] = norm(o.getPropertyByName(p))
            except Exception:
                pass
        if o.TypeId == "Sketcher::SketchObject":
            props["Constraints"] = tuple((c.Name, c.Type, round(c.Value, 6)) for c in o.Constraints)
            props["Geometry"] = len(o.Geometry)
        out[o.Name] = (o.TypeId, props)
    return out


def diff(written, edited):
    """[(kind, name, detail)] kind: added, removed, changed (detail {prop: (old, new)}), constraint."""
    a, b = snapshot(written), snapshot(edited)
    out = []
    for name in sorted(set(b) - set(a)):
        out.append(("added", name, b[name][0]))
    for name in sorted(set(a) - set(b)):
        out.append(("removed", name, a[name][0]))
    for name in sorted(set(a) & set(b)):
        pa, pb = a[name][1], b[name][1]
        ch = {p: (pa.get(p), pb.get(p)) for p in set(pa) | set(pb) if pa.get(p) != pb.get(p)}
        cons = ch.pop("Constraints", None)
        if cons:
            for ca, cb in zip(*cons):
                if ca != cb:
                    out.append(("constraint", name, (cb[0], ca[2], cb[2])))
            if len(cons[0]) != len(cons[1]):
                out.append(("changed", name, {"Constraints": (len(cons[0]), len(cons[1]))}))
        if ch:
            out.append(("changed", name, ch))
    return out


def _bid(obj):
    """The BodyId of the board an object belongs to ('' when it is no board's)."""
    for o in (obj, getattr(obj, "getParentGeoFeatureGroup", lambda: None)()):
        bid = getattr(o, "BodyId", "") if o is not None else ""
        if bid:
            return bid
    return ""


def _feature_of(doc, sk):
    for o in doc.Objects:
        prof = getattr(o, "Profile", None)
        if prof is not None and (prof == sk or (isinstance(prof, tuple) and prof and prof[0] == sk)):
            return o
    return None


class Ids:
    """Op IDs in the window's shape (`<prefix><serial>_<32 hex>`), numbered after the ones already in use."""

    def __init__(self, reserved):
        self.serial = {}
        for r in reserved:
            m = re.match(r"^([a-z]+)(\d+)_", str(r))
            if m:
                self.serial[m[1]] = max(self.serial.get(m[1], 0), int(m[2]))
        self.made = []

    def __call__(self, kind):
        prefix = OP_PREFIXES[kind]
        self.serial[prefix] = self.serial.get(prefix, 0) + 1
        made = f"{prefix}{self.serial[prefix]}_{secrets.token_hex(16)}"
        self.made.append(made)
        return made


def translate(changes, written, edited, ops, new_id):
    """ops for the changes. `ops`: the model's op list. Returns (new_ops, removed_op_ids, verdicts [(change, verdict,
    why)]); verdict 'op' (translated), 'ignored' (an origin or helper), 'native only' (Napkin has no action for it) or
    'flag' (can't be read)."""
    new_ops, removed, verdicts = [], set(), []
    added = {name for kind, name, _ in changes if kind == "added"}
    done = set()
    for ch in changes:
        kind, name, detail = ch
        if name in done:
            continue
        if kind == "constraint":
            cname, old, new = detail
            bid = _bid(edited.getObject(name))
            if not cname or not bid:
                verdicts.append((ch, "native only", "an unnamed constraint: Napkin names the ones it edits"))
                continue
            new_ops.append(dict(id=new_id("property_edit"), type="property_edit", body=bid, object=name,
                                property=f"Constraints.{cname}", value=f"{new} mm", mode="value"))
            verdicts.append((ch, "op", "property_edit on the sketch's named constraint"))
        elif kind == "changed":
            obj = edited.getObject(name)
            bid = _bid(obj)
            for prop, (old, new) in sorted(detail.items()):
                if obj.TypeId == "PartDesign::Body" and prop == "Label" and bid:
                    new_ops.append(dict(id=new_id("rename"), type="rename", kind="board", object_id=bid, label=new))
                    verdicts.append((ch, "op", "rename"))
                elif obj.TypeId == "PartDesign::Body" and prop == "Placement" and bid:
                    a, b = old, new
                    if a[3:] != b[3:]:
                        verdicts.append((ch, "flag", "a turn: Napkin's rotate isn't read back yet"))
                        continue
                    vec = [round(y - x, 6) for x, y in zip(a[:3], b[:3])]
                    new_ops.append(dict(id=new_id("move"), type="move", targets=[bid], vector=vec))
                    verdicts.append((ch, "op", "move"))
                elif prop in LENGTH_PROPS and isinstance(new, float) and bid:
                    new_ops.append(dict(id=new_id("property_edit"), type="property_edit", body=bid, object=name,
                                        property=prop, value=f"{new} mm", mode="value"))
                    verdicts.append((ch, "op", f"property_edit {prop}"))
                elif name in added or prop in ("SSOp", "SSOps"):
                    pass
                else:
                    verdicts.append((ch, "flag", f"{prop} changed; no Napkin action for it here"))
        elif kind == "removed":
            obj = written.getObject(name)
            made = [i for i in (getattr(obj, "SSOps", "") or getattr(obj, "SSOp", "")).split(",") if i]
            rect = getattr(obj, "RectId", "")
            if made:
                removed.update(made)
                verdicts.append((ch, "op", f"take op {','.join(made)} out of the history"))
            elif rect:
                removed.add(rect)
                verdicts.append((ch, "op", f"take the drawing {rect} out with its cut"))
            elif obj.TypeId == "PartDesign::Body" and getattr(obj, "BodyId", ""):
                verdicts.append((ch, "op", f"take board {getattr(obj, 'BodyId', '')} out of the history"))
            elif obj.TypeId.startswith(("App::", "Part::")):
                verdicts.append((ch, "ignored", "an origin or helper object"))
            else:
                verdicts.append((ch, "flag", "a feature Napkin didn't make a note of"))
        elif kind == "added":
            obj = edited.getObject(name)
            t = obj.TypeId
            bid = _bid(obj)
            if t == "Sketcher::SketchObject":
                continue          # read with the feature that uses it
            if not bid and not t.startswith(("App::", "Part::")):
                verdicts.append((ch, "flag", "a feature outside any board"))
            elif why := _unread(obj):
                verdicts.append((ch, "flag", why))
            elif t == "PartDesign::Hole":
                sk = obj.Profile[0]
                c = sk.Geometry[0]
                centre = sk.getGlobalPlacement().multVec(c.Center)
                normal = sk.getGlobalPlacement().Rotation.multVec(V(0, 0, 1))
                op = dict(id=new_id("hole"), type="hole", face=dict(body=bid, normal=list(normal), point=list(centre)),
                          center=list(centre), diameter=obj.Diameter.Value)
                if obj.DepthType == "Dimension":
                    op.update(depth_type="blind", depth=obj.Depth.Value)
                if obj.HoleCutType == "Countersink":
                    op.update(cut_type="countersink", cut_diameter=obj.HoleCutDiameter.Value,
                              cut_angle=obj.HoleCutCountersinkAngle.Value)
                elif obj.HoleCutType == "Counterbore":
                    op.update(cut_type="counterbore", cut_diameter=obj.HoleCutDiameter.Value, cut_depth=obj.HoleCutDepth.Value)
                new_ops.append(op)
                done.add(sk.Name)
                verdicts.append((ch, "op", "hole"))
            elif t in ("PartDesign::Pocket", "PartDesign::Pad"):
                sk = obj.Profile[0] if isinstance(obj.Profile, tuple) else obj.Profile
                lines = [g for g in sk.Geometry if g.__class__.__name__ == "LineSegment"]
                if len(sk.Geometry) != 4 or len(lines) != 4 or obj.Type != "Length":
                    verdicts.append((ch, "native only", "not a rectangle pulled a length"))
                    continue
                gp = sk.getGlobalPlacement()
                pts = [gp.multVec(g.StartPoint) for g in lines]
                normal = gp.Rotation.multVec(V(0, 0, 1))
                x, y = pts[1] - pts[0], pts[3] - pts[0]
                if abs(x.normalize().dot(y.normalize())) > 1e-6:
                    verdicts.append((ch, "native only", "a four-sided shape that isn't a rectangle"))
                    continue
                w, h = (pts[1] - pts[0]).Length, (pts[3] - pts[0]).Length
                if x.cross(y).dot(normal) < 0:      # Napkin's rect turns x into y about the face's normal
                    x, y, w, h = y, x, h, w
                direction = None
                if getattr(obj, "UseCustomVector", False):
                    body = obj.getParentGeoFeatureGroup()
                    rot = body.getGlobalPlacement().Rotation if body is not None else App.Rotation()
                    sweep = unit(rot.multVec(V(obj.Direction))) * (-1 if obj.Reversed else 1)
                    outward = sweep * (-1 if t == "PartDesign::Pocket" else 1)
                    if outward.dot(normal) <= TOL:
                        verdicts.append((ch, "flag", "pulled along a direction that doesn't match the face"))
                        continue
                    if outward.dot(normal) < 1.0 - 1e-6:
                        direction = list(outward)
                rid = new_id("rect")
                new_ops.append(dict(id=rid, type="rect", plane=dict(on=dict(body=bid, normal=list(normal),
                                                                            point=list(pts[0]))),
                                    x=list(x.normalize()), corner=[0, 0], size=[w, h]))
                dist = obj.Length.Value * (-1 if t == "PartDesign::Pocket" else 1)
                pp = dict(id=new_id("push_pull"), type="push_pull", target=dict(rect=rid), distance=dist)
                if direction is not None:
                    pp["direction"] = direction
                new_ops.append(pp)
                done.add(sk.Name)
                verdicts.append((ch, "op", "rect on the face + push_pull"))
            elif t == "PartDesign::Fillet":
                base, subs = obj.Base
                targets = []
                for s in subs:
                    e = base.Shape.getElement(s)
                    place = obj.getParentGeoFeatureGroup().Placement      # the feature's shape is in its board's frame
                    targets.append(dict(body=bid, a=list(place.multVec(e.Vertexes[0].Point)),
                                        b=list(place.multVec(e.Vertexes[-1].Point))))
                new_ops.append(dict(id=new_id("fillet"), type="fillet", targets=targets, radius=obj.Radius.Value))
                verdicts.append((ch, "op", "fillet on edges found by their ends"))
            elif t == "PartDesign::Chamfer":
                op, why = _chamfer_op(obj, bid)
                if op is None:
                    verdicts.append((ch, "flag", why))
                    continue
                new_ops.append(dict(op, id=new_id("chamfer")))
                verdicts.append((ch, "op", "chamfer on edges found by their ends"))
            elif t.startswith(("App::", "Part::")):
                verdicts.append((ch, "ignored", "an origin or helper object"))
            else:
                verdicts.append((ch, "native only", f"Napkin has no action for {t}"))
    # the sketches of added features that were read stay quiet; any other added sketch is reported
    for kind, name, detail in changes:
        if kind == "added" and detail == "Sketcher::SketchObject" and name not in done:
            if _feature_of(edited, edited.getObject(name)) is None:
                verdicts.append(((kind, name, detail), "native only", "a sketch no feature uses"))
    return new_ops, removed, verdicts


# What `translate` reads of each added feature it turns into an action; a setting here away from its default is one
# Napkin's action wouldn't make, so the feature is said (flagged), not read without it (H837).
UNREAD = {
    "PartDesign::Pad": dict(Reversed=False, Midplane=False, SideType="One side", TaperAngle=0.0, Offset=0.0),
    "PartDesign::Hole": dict(Threaded=False, Tapered=False, Reversed=False, Midplane=False,
                             DepthType=("Dimension", "ThroughAll"), HoleCutType=("None", "Countersink", "Counterbore")),
    "PartDesign::Fillet": dict(UseAllEdges=False),
    "PartDesign::Chamfer": dict(UseAllEdges=False),
}
UNREAD["PartDesign::Pocket"] = UNREAD["PartDesign::Pad"]
UNREAD_WORDS = {"Reversed": "reversed", "Midplane": "symmetric to its sketch", "SideType": "two-sided",
                "TaperAngle": "tapered", "Offset": "offset",
                "Threaded": "threaded", "Tapered": "tapered", "DepthType": "made to a face or a shape, not a depth",
                "HoleCutType": "a cut Napkin's hole has no shape for", "UseAllEdges": "on every edge"}


def _unread(obj):
    """Why an added feature can't be read as Napkin's action without losing something; "" when it can (UNREAD)."""
    t = obj.TypeId
    for prop, want in UNREAD.get(t, {}).items():
        have = getattr(obj, prop, None)
        if have is None:
            continue
        have = getattr(have, "Value", have)
        ok = have in want if isinstance(want, tuple) else (abs(float(have) - want) < 1e-9 if isinstance(want, float)
                                                           else have == want)
        if not ok:
            return UNREAD_WORDS[prop]
    if t in ("PartDesign::Pad", "PartDesign::Pocket") and getattr(obj, "UseCustomVector", False):
        if getattr(obj, "AlongSketchNormal", True):
            return "measured along the sketch normal instead of its custom direction"
        if V(getattr(obj, "Direction", V())).Length < 1e-9:
            return "pulled along a zero direction"
    if t == "PartDesign::Hole":
        if obj.DepthType == "Dimension" and obj.DrillPoint != "Flat":
            return "a pointed bottom (Napkin's blind holes are flat)"
        sk = obj.Profile[0] if obj.Profile else None
        if sk is None or len([g for g in sk.Geometry if g.__class__.__name__ in ("Circle", "Point")]) != 1:
            return "not one hole at one point"
    return ""


CHAMFER_KINDS = {"Equal distance": "equal", "Two distances": "distances", "Distance and Angle": "angle"}


def _chamfer_op(obj, bid):
    """A PartDesign::Chamfer as Napkin's `chamfer` op, without its id (H837): its type, sizes or angle, and which face
    its Size is on. FreeCAD measures Size from the face its own order puts first, which differs by edge (fillet.py
    `chamfer_groups`); Napkin's `flip` says the Size is on the other face than its reference one. Returns
    (None, why) when Napkin's chamfer can't say it."""
    from fillet import FilletActions
    kind = CHAMFER_KINDS.get(obj.ChamferType)
    if kind is None:
        return None, f"a {obj.ChamferType} chamfer: Napkin's chamfer has no such kind"
    base, subs = obj.Base
    shape = base.Shape
    place = obj.getParentGeoFeatureGroup().Placement      # the feature's shape is in its board's frame
    targets = []
    for s in subs:
        e = shape.getElement(s)
        targets.append(dict(body=bid, a=list(place.multVec(e.Vertexes[0].Point)), b=list(place.multVec(e.Vertexes[-1].Point))))
    op = dict(type="chamfer", targets=targets, size=obj.Size.Value)
    if kind == "equal":
        return op, ""
    groups = FilletActions.chamfer_groups(shape, list(subs), False)     # the FlipDirection each edge needs for no flip
    flips = {bool(obj.FlipDirection) != need for need, names in groups.items() for _ in names}
    if len(flips) != 1:
        return None, "a chamfer whose Size lands on the top or front face of some edges and not others"
    op.update(kind=kind, size2=obj.Size2.Value if kind == "distances" else obj.Angle.Value)
    if flips.pop():
        op["flip"] = True
    return op, ""


def _read_freecad_actions(base_ops, base_tree, ids, edited_doc, edited_model):
    """Replay `base_ops` in a scratch Session, diff FreeCAD's save against it, translate the changes into Napkin
    actions, and settle ties (I133). Returns None if `base_ops` won't replay; else a tuple with the open scratch
    Session (caller owns closing it)."""
    from plane_fit import settle_outside_ties
    from session import Session
    base_sess = Session(None)
    try:
        base_sess.ids = type(ids)()
        base_sess.ids.owners = dict(ids.owners)
        base_sess.ids.reserved = set(ids.reserved)
        base_sess.sync(base_ops)
        if [e["status"] for e in base_sess.applied] != ["ok"] * len(base_ops):
            base_sess.close()
            return None
        if base_tree and base_tree.get("path") == [o["id"] for o in base_ops]:
            base_sess.tree = deepcopy(base_tree)       # the other paths the person already had stay
        changes = diff(base_sess.doc, edited_doc)
        new_id = Ids(set(ids.reserved) | set(base_sess.ids.reserved))
        new_ops, removed, verdicts = translate(changes, base_sess.doc, edited_doc, base_ops, new_id)
        overrides, _ = settle_outside_ties(edited_model, before_model=base_sess.model)  # after the diff: what ties move isn't FreeCAD's edit (I133)
        untied = []
        for o in overrides:
            if o["tie"]:
                untied.append(dict(id=new_id("untie"), type="untie", body=o["body"], tie=o["tie"], note=o["note"]))
            for op in new_ops:       # a typed tied length breaks its own link; the history says why
                if not o["tie"] and op.get("object") == o["feature"]:
                    op["note"] = o["note"]
        return base_sess, changes, new_ops, removed, verdicts, untied, overrides, new_id
    except Exception:
        base_sess.close()
        raise


def _rebuilt_differs(scratch, ops, edited_model):
    """Rebuild `scratch` (Napkin's version FreeCAD opened) with `ops` (it, less what FreeCAD took out, plus what was
    read from FreeCAD) and compare every board with FreeCAD's own solid. None when they are the same; else (the board
    or None, why): what Napkin read isn't what FreeCAD saved, and nothing may be guessed (H837)."""
    from project_files import _same_solid
    scratch.sync(ops)
    if any(e["status"] != "ok" for e in scratch.applied):
        bad = [(e["op"], e.get("message")) for e in scratch.applied if e["status"] != "ok"]
        return None, f"an action read from FreeCAD was refused: {str(bad)[:300]}"
    mine, theirs = scratch.model.bodies(), edited_model.bodies()
    if set(mine) != set(theirs):
        return None, "the boards differ"
    for bid, obj in theirs.items():
        if not _same_solid(edited_model.board(obj).world_shape(), scratch.model.board(mine[bid]).world_shape()):
            return bid, f"board {bid} differs from FreeCAD's"
    return None


def come_back(sess, kept, edited, edited_model, tree=None):
    """Read FreeCAD's save (`edited`, an open document) as actions. `kept`: the entries of the journal the file
    holds. Returns None when it can't be read as Napkin's actions (or the rebuilt boards differ from FreeCAD's);
    else {"session": the scratch Session holding the rebuilt model, "ids": the new ops' IDs, "verdicts": [...]}."""
    from export import drawing_content, restore_drawings
    from session import OpError
    if any(e["type"] == "freecad_save" for e in kept):
        return None
    keep_active = sess.doc.Name if sess.doc is not None else None
    scratch = None
    try:
        ops = [e["op"] for e in kept]
        read = _read_freecad_actions(ops, tree, sess.ids, edited, edited_model)
        if read is None:
            raise OpError("the file's own actions don't replay")
        scratch, _, new_ops, removed, verdicts, untied, overrides, new_id = read
        if not new_ops and not removed:
            raise OpError("nothing Napkin can read")
        if any(v in ("native only", "flag") for _, v, _ in verdicts):
            bad = [(c, why) for c, v, why in verdicts if v in ("native only", "flag")]
            raise OpError(f"a change with no Napkin action: {str(bad)[:300]}")
        differs = _rebuilt_differs(scratch, [op for op in ops if op["id"] not in removed] + untied + new_ops, edited_model)
        if differs:
            raise OpError(differs[1])
        pages = drawing_content(edited)
        if pages:                       # the page comes as FreeCAD saved it, with whatever was done to it there (H842)
            restore_drawings(scratch.doc, pages)
        return {"session": scratch, "ids": list(new_id.made), "verdicts": verdicts, "removed": sorted(removed),
                "tie_notes": [o["note"] for o in overrides]}
    except Exception as e:
        print(f"WORKER come_back: kept as FreeCAD's: {type(e).__name__}: {e}", flush=True)
        if scratch is not None:
            scratch.close()
        if keep_active:
            App.setActiveDocument(keep_active)
        return None


def _fmt_val(prop, val):
    """Human value for the clash bar (e.g. '650 mm', '(10, 0, 0) mm')."""
    if prop == "Placement" and isinstance(val, tuple) and len(val) >= 3:
        return f"({val[0]:g}, {val[1]:g}, {val[2]:g}) mm"
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return f"{float(val):g} mm"
    if isinstance(val, str):
        return f'"{val}"'
    return str(val)


def _board_label(doc, bid):
    for o in doc.Objects:
        if getattr(o, "BodyId", "") == bid:
            return o.Label or bid
    return bid


def _body_removals(changes, base_doc, other_doc):
    """{bid: (name, label)} for boards deleted between base_doc and other_doc."""
    out = {}
    for kind, name, detail in changes:
        obj = base_doc.getObject(name)
        if obj is None:
            continue
        if kind == "removed" and detail == "PartDesign::Body":
            bid = getattr(obj, "BodyId", "")
            if bid:
                out[bid] = (name, obj.Label or bid)
        elif kind == "changed" and obj.TypeId == "PartDesign::Body" and "SSRole" in detail:
            _, new_role = detail["SSRole"]
            if new_role == "deleted":
                bid = getattr(obj, "BodyId", "")
                if bid:
                    out[bid] = (name, obj.Label or bid)
    return out


def _describe_added(type_id):
    return {
        "PartDesign::Hole": "added a hole",
        "PartDesign::Fillet": "added a fillet",
        "PartDesign::Chamfer": "added a chamfer",
        "PartDesign::Pocket": "cut a pocket",
        "PartDesign::Pad": "added material",
    }.get(type_id, f"added {type_id.split('::')[-1]}")


def _describe_prop(prop, val):
    if prop == "Placement":
        return "moved it"
    if prop == "Label":
        return f'renamed it to "{val}"'
    word = PROP_WORDS.get(prop, prop.lower())
    return f"changed its {word} to {_fmt_val(prop, val)}"


def _change_keys(changes, base_doc, other_doc):
    """Map each meaningful change to {(bid, name, subkey): dict} so two sides can be compared by feature."""
    added_names = {name for kind, name, _ in changes if kind == "added"}
    # Skip sketches owned by a newly added feature (translate reads them together).
    owned_sketches = set()
    for kind, name, detail in changes:
        if kind == "added" and detail != "Sketcher::SketchObject":
            obj = other_doc.getObject(name)
            prof = getattr(obj, "Profile", None) if obj is not None else None
            sk = prof[0] if isinstance(prof, tuple) and prof else prof
            if sk is not None and hasattr(sk, "Name"):
                owned_sketches.add(sk.Name)
    out = {}
    for kind, name, detail in changes:
        if kind == "constraint":
            cname, old, new = detail
            obj = other_doc.getObject(name)
            bid = _bid(obj) if obj is not None else ""
            if not bid:
                continue
            label = _board_label(base_doc, bid)
            out[(bid, name, f"Constraints.{cname}")] = {
                "bid": bid, "label": label, "what": cname or "constraint",
                "old": old, "new": new, "fmt": _fmt_val("Length", new),
                "desc": f"changed {cname or 'a constraint'} to {_fmt_val('Length', new)}",
                "prop": "Length",
            }
        elif kind == "changed":
            if name in added_names:
                continue
            obj = other_doc.getObject(name)
            bid = _bid(obj) if obj is not None else ""
            if not bid:
                continue
            label = _board_label(base_doc, bid)
            for prop, (old, new) in detail.items():
                if prop in META_PROPS:
                    continue
                word = PROP_WORDS.get(prop, prop.lower())
                out[(bid, name, prop)] = {
                    "bid": bid, "label": label, "what": word,
                    "old": old, "new": new, "fmt": _fmt_val(prop, new),
                    "desc": _describe_prop(prop, new),
                    "prop": prop,
                }
        elif kind == "removed":
            obj = base_doc.getObject(name)
            if obj is None or obj.TypeId.startswith(("App::", "Part::")):
                continue
            bid = _bid(obj)
            if not bid:
                continue
            label = _board_label(base_doc, bid)
            out[(bid, name, "removed")] = {
                "bid": bid, "label": label, "what": obj.Label or name,
                "old": obj.TypeId, "new": None, "fmt": "removed",
                "desc": f"removed {obj.Label or name}",
                "prop": "removed",
            }
        elif kind == "added":
            if name in owned_sketches or detail.startswith(("App::", "Part::")):
                continue
            obj = other_doc.getObject(name)
            bid = _bid(obj) if obj is not None else ""
            if not bid:
                continue
            label = _board_label(base_doc, bid)
            out[(bid, name, "added")] = {
                "bid": bid, "label": label, "what": obj.Label or name,
                "old": None, "new": detail, "fmt": _describe_added(detail),
                "desc": _describe_added(detail),
                "prop": "added",
            }
    return out


def _board_changes(keys_map, bid):
    return [v for v in keys_map.values() if v["bid"] == bid]


def _edge_key(e, place):
    """Canonical world-space endpoint pair for an edge (sorted, rounded to 0.05 mm)."""
    a = place.multVec(e.Vertexes[0].Point)
    b = place.multVec(e.Vertexes[-1].Point)
    pa = (round(a.x * 20) / 20.0, round(a.y * 20) / 20.0, round(a.z * 20) / 20.0)
    pb = (round(b.x * 20) / 20.0, round(b.y * 20) / 20.0, round(b.z * 20) / 20.0)
    return (pa, pb) if pa <= pb else (pb, pa)


def _edges_match(ea, eb, tol=0.2):
    def close(p, q):
        return abs(p[0] - q[0]) <= tol and abs(p[1] - q[1]) <= tol and abs(p[2] - q[2]) <= tol
    return (close(ea[0], eb[0]) and close(ea[1], eb[1])) or (close(ea[0], eb[1]) and close(ea[1], eb[0]))


def _added_dressups(changes, doc):
    """List of added Fillet/Chamfer features with their world-space edge keys and sizes."""
    out = []
    for kind, name, detail in changes:
        if kind != "added" or detail not in ("PartDesign::Fillet", "PartDesign::Chamfer"):
            continue
        obj = doc.getObject(name)
        if obj is None:
            continue
        bid = _bid(obj)
        if not bid:
            continue
        base, subs = obj.Base
        place = obj.getParentGeoFeatureGroup().Placement
        edges = []
        for s in subs:
            try:
                edges.append(_edge_key(base.Shape.getElement(s), place))
            except Exception:
                pass
        is_fillet = detail == "PartDesign::Fillet"
        val = float(obj.Radius.Value) if is_fillet else float(obj.Size.Value)
        out.append({
            "bid": bid, "name": name, "kind": "fillet" if is_fillet else "chamfer",
            "prop": "Radius" if is_fillet else "Size", "value": round(val, 6), "edges": edges,
        })
    return out


def _local_extents(body):
    """(XLength, YLength, ZLength) of a Body's shape in its local frame."""
    bb = body.Shape.BoundBox
    return (round(bb.XLength, 4), round(bb.YLength, 4), round(bb.ZLength, 4))


def _length_edit_along(ops, base_doc, bid, change):
    """The one length edit of FreeCAD's that made this board `change` longer (or shorter), or None."""
    found = []
    for op in ops:
        if op.get("type") != "property_edit" or op.get("body") != bid or op.get("mode") != "value":
            continue
        obj, prop = base_doc.getObject(op["object"]), op["property"]
        if prop == "Length" and hasattr(obj, "Length"):
            old = float(obj.Length)
        elif prop.startswith("Constraints."):
            try:
                old = float(obj.getDatum(prop.split(".", 1)[1]))
            except (AttributeError, NameError, ValueError):
                continue
        else:
            continue
        if abs(float(op["value"].split()[0]) - old - change) < 1e-3:
            found.append(op)
    return found[0] if len(found) == 1 else None


def _make_length_clash(bid, label, what, fc_mm, nk_mm):
    fc_s, nk_s = f"{fc_mm:g} mm", f"{nk_mm:g} mm"
    return {
        "kind": "same_value", "body": bid, "label": label, "what": what,
        "unit_kind": "length", "fc_mm": round(float(fc_mm), 4), "napkin_mm": round(float(nk_mm), 4),
        "text": f"{label}'s {what}: {fc_s} in FreeCAD, {nk_s} here",
        "fc_value": fc_s, "napkin_value": nk_s,
    }


def _make_point_clash(bid, label, fc_pt, nk_pt):
    fc_p = [round(float(x), 4) for x in fc_pt[:3]]
    nk_p = [round(float(x), 4) for x in nk_pt[:3]]
    fc_s = _fmt_val("Placement", tuple(fc_p))
    nk_s = _fmt_val("Placement", tuple(nk_p))
    return {
        "kind": "same_value", "body": bid, "label": label, "what": "position",
        "unit_kind": "point", "fc_point_mm": fc_p, "napkin_point_mm": nk_p,
        "text": f"{label}'s position: {fc_s} in FreeCAD, {nk_s} here",
        "fc_value": fc_s, "napkin_value": nk_s,
    }


def _revive_deleted_board_ops(bid, base_ops, edited_doc, fc_ops, new_id):
    """Build append-only ops that recreate a board Napkin deleted with FreeCAD's edits on top, using fresh IDs."""
    # Find the rect + new_board that created `bid` in base_ops.
    nb_op = next((o for o in base_ops if o.get("type") == "new_board" and o.get("body") == bid), None)
    if nb_op is None:
        return None
    rid = nb_op.get("target", {}).get("rect")
    rect_op = next((o for o in base_ops if o.get("id") == rid), None)
    if rect_op is None:
        return None
    new_rid = new_id("rect")
    new_bid = new_id("body")
    r_copy = deepcopy(rect_op)
    r_copy["id"] = new_rid
    nb_copy = deepcopy(nb_op)
    nb_copy["id"] = new_id("new_board")
    nb_copy["target"] = {"rect": new_rid}
    nb_copy["body"] = new_bid
    # If FreeCAD changed the board's main Pad Length, put it directly on new_board.distance.
    edited_body = next((o for o in edited_doc.Objects if getattr(o, "BodyId", "") == bid), None)
    if edited_body is not None:
        pads = [o for o in edited_body.Group if o.TypeId == "PartDesign::Pad"]
        if pads:
            nb_copy["distance"] = float(pads[0].Length.Value)
    out = [r_copy, nb_copy]
    # Keep the board's label if it had one.
    if edited_body is not None and edited_body.Label:
        out.append({"id": new_id("rename"), "type": "rename", "kind": "board",
                    "object_id": new_bid, "label": edited_body.Label})
    # Carry over any move/hole/fillet/chamfer ops FreeCAD made on `bid` to `new_bid`.
    for op in fc_ops:
        if op.get("type") == "move" and bid in op.get("targets", []):
            out.append(dict(op, id=new_id("move"), targets=[new_bid]))
        elif op.get("type") == "hole" and op.get("face", {}).get("body") == bid:
            out.append(dict(op, id=new_id("hole"), face=dict(op["face"], body=new_bid)))
        elif op.get("type") in ("fillet", "chamfer") and any(t.get("body") == bid for t in op.get("targets", [])):
            out.append(dict(op, id=new_id(op["type"]),
                            targets=[dict(t, body=new_bid) if t.get("body") == bid else t for t in op["targets"]]))
    return out


def _cannot_merge_reason(bad, base_doc, edited_doc):
    """Short sentence for Picture 3 (matches probes/T551-both-changed/3-cannot-merge-switch-or-stay.png)."""
    (kind, name, detail), verdict, why = bad[0]
    obj = edited_doc.getObject(name) or base_doc.getObject(name)
    bid = _bid(obj) if obj is not None else ""
    label = _board_label(edited_doc if edited_doc.getObject(name) else base_doc, bid) if bid else "Model"
    if kind == "added" and isinstance(detail, str) and "::" in detail:
        short = detail.split("::")[-1]
        if verdict == "flag":           # an action Napkin has, but not made this way (H837)
            return f"{label}: {short}, added in FreeCAD: {why}."
        return f"{label}: {short}, added in FreeCAD. Napkin has no action like it."
    return f"{label}: {why}."


def analyze_both_changed(base_ops, base_tree, live_sess, edited_doc, edited_model):
    """Compare FreeCAD's saved document and Napkin's live document against their common base version (`base_ops`).

    Never rewrites any op already in Napkin's line: merged ops are always `live_ops + appended_fc_ops`, all in one
    undo group so one Undo restores Napkin's exact pre-merge state.

    Returns a dict with `kind`:
      - 'cannot_merge': FreeCAD made a change Napkin has no action for, or the merged ops can't replay cleanly.
      - 'clean_merge': Both changed different things; `merged_ops` holds both cleanly.
      - 'clash': Both changed the same value/feature/edge/extent, or one deleted what the other edited; `clashes`
        lists each clash (FreeCAD's value first, with numeric mm fields for viewport unit formatting) and
        `merged_ops` has FreeCAD winning every clash.
    """
    from session import Session

    keep_active = live_sess.doc.Name if live_sess.doc is not None else None
    base_sess = None
    verify = None
    try:
        read = _read_freecad_actions(base_ops, base_tree, live_sess.ids, edited_doc, edited_model)
        if read is None:
            return {"kind": "cannot_merge",
                    "reason": "Napkin couldn't replay the version FreeCAD opened, so it can't compare the two sets of changes."}
        base_sess, fc_changes, fc_ops, fc_removed, fc_verdicts, untied, overrides, new_id = read
        reserved = set(live_sess.ids.reserved) | set(base_sess.ids.reserved)
        bad = [(c, v, why) for c, v, why in fc_verdicts if v in ("native only", "flag")]
        if bad:
            return {"kind": "cannot_merge", "reason": _cannot_merge_reason(bad, base_sess.doc, edited_doc),
                    "verdicts": fc_verdicts}
        if not fc_ops and not fc_removed:
            return {"kind": "cannot_merge",
                    "reason": "FreeCAD saved a change Napkin couldn't read as an action.",
                    "verdicts": fc_verdicts}

        napkin_changes = diff(base_sess.doc, live_sess.doc)
        fc_deleted = _body_removals(fc_changes, base_sess.doc, edited_doc)
        napkin_deleted = _body_removals(napkin_changes, base_sess.doc, live_sess.doc)
        fc_keys = _change_keys(fc_changes, base_sess.doc, edited_doc)
        napkin_keys = _change_keys(napkin_changes, base_sess.doc, live_sess.doc)

        # Any non-body feature removal in FreeCAD can't be appended without rewriting Napkin's history.
        deleted_body_op_ids = set()
        for kind, name, _ in fc_changes:
            if kind == "removed":
                obj = base_sess.doc.getObject(name)
                if obj is not None and _bid(obj) in fc_deleted:
                    for oid in (getattr(obj, "SSOps", "") or getattr(obj, "SSOp", "")).split(","):
                        if oid:
                            deleted_body_op_ids.add(oid)
                    if getattr(obj, "RectId", ""):
                        deleted_body_op_ids.add(getattr(obj, "RectId", ""))
        non_body_removed = fc_removed - deleted_body_op_ids
        if non_body_removed:
            return {"kind": "cannot_merge",
                    "reason": "FreeCAD removed a feature from an existing board. Switch or stay to choose.",
                    "verdicts": fc_verdicts}

        clashes = []
        fc_deleted_edited = set()
        napkin_deleted_edited = set()
        clashed_length_boards = set()
        both_sized = []         # (board, axis, how FreeCAD changed it, its length there): FreeCAD's is the merged board's

        for bid, (_, label) in sorted(fc_deleted.items()):
            if bid in napkin_deleted:
                continue  # Both deleted the same board: they agree.
            n_ch = _board_changes(napkin_keys, bid)
            if n_ch:
                fc_deleted_edited.add(bid)
                what = "; ".join(c["desc"] for c in n_ch)
                clashes.append({"kind": "fc_deleted", "body": bid, "label": label, "unit_kind": "text",
                                "text": f"{label} was deleted in FreeCAD; you {what}",
                                "fc_value": "deleted", "napkin_value": what})

        for bid, (_, label) in sorted(napkin_deleted.items()):
            if bid in fc_deleted:
                continue
            f_ch = _board_changes(fc_keys, bid)
            if f_ch:
                napkin_deleted_edited.add(bid)
                what = "; ".join(c["desc"] for c in f_ch)
                clashes.append({"kind": "napkin_deleted", "body": bid, "label": label, "unit_kind": "text",
                                "text": f"{label} was deleted here; FreeCAD {what}",
                                "fc_value": what, "napkin_value": "deleted"})

        for key in sorted(set(fc_keys) & set(napkin_keys)):
            bid, obj_name, subkey = key
            if bid in fc_deleted or bid in napkin_deleted or subkey == "added":
                continue
            fc_info = fc_keys[key]
            nk_info = napkin_keys[key]
            if fc_info["new"] == nk_info["new"]:
                continue  # Same exact value on both sides: not a clash.
            label = fc_info["label"]
            what = fc_info["what"]
            prop = fc_info.get("prop", "")
            if prop == "Placement":
                clashes.append(_make_point_clash(bid, label, fc_info["new"], nk_info["new"]))
            elif prop in LENGTH_PROPS and isinstance(fc_info["new"], (int, float)) and isinstance(nk_info["new"], (int, float)):
                clashes.append(_make_length_clash(bid, label, what, fc_info["new"], nk_info["new"]))
                if prop == "Length":
                    clashed_length_boards.add(bid)
            else:
                fc_val, nk_val = fc_info["fmt"], nk_info["fmt"]
                clashes.append({
                    "kind": "same_value", "body": bid, "label": label, "what": what, "unit_kind": "text",
                    "text": f"{label}'s {what}: {fc_val} in FreeCAD, {nk_val} here",
                    "fc_value": fc_val, "napkin_value": nk_val,
                })

        # Board-level dimension clash check (catches push_pull vs Pad.Length, resize_stock vs Sketch constraint, etc.).
        base_bodies = base_sess.model.bodies()
        live_bodies = live_sess.model.bodies()
        edited_bodies = edited_model.bodies()
        for bid in sorted(set(base_bodies) & set(live_bodies) & set(edited_bodies)):
            if bid in fc_deleted or bid in napkin_deleted:
                continue
            b_ext = _local_extents(base_bodies[bid])
            n_ext = _local_extents(live_bodies[bid])
            f_ext = _local_extents(edited_bodies[bid])
            both_sized += [(bid, ax, f - b, f) for ax, (b, n, f) in enumerate(zip(b_ext, n_ext, f_ext))
                           if abs(n - b) > 1e-3 and abs(f - b) > 1e-3]
            if bid in clashed_length_boards:
                continue
            for ax in range(3):
                if abs(n_ext[ax] - b_ext[ax]) > 1e-3 and abs(f_ext[ax] - b_ext[ax]) > 1e-3 and abs(f_ext[ax] - n_ext[ax]) > 1e-3:
                    label = _board_label(base_sess.doc, bid)
                    clashes.append(_make_length_clash(bid, label, "length", f_ext[ax], n_ext[ax]))
                    clashed_length_boards.add(bid)
                    break

        # Same-edge dress-up clash check (fillet vs fillet, chamfer vs chamfer, fillet vs chamfer).
        fc_dressups = _added_dressups(fc_changes, edited_doc)
        nk_dressups = _added_dressups(napkin_changes, live_sess.doc)
        dressup_overrides = {}  # (bid, fc_kind) -> (nk_obj_name, prop, fc_value)
        for fd in fc_dressups:
            if fd["bid"] in fc_deleted or fd["bid"] in napkin_deleted:
                continue
            for nd in nk_dressups:
                if nd["bid"] != fd["bid"]:
                    continue
                if any(_edges_match(fe, ne) for fe in fd["edges"] for ne in nd["edges"]):
                    label = _board_label(base_sess.doc, fd["bid"])
                    if fd["kind"] != nd["kind"]:
                        return {
                            "kind": "cannot_merge",
                            "reason": (f"{label}'s edge: {fd['value']:g} mm {fd['kind']} in FreeCAD, "
                                       f"{nd['value']:g} mm {nd['kind']} here. Switch or stay to choose."),
                            "verdicts": fc_verdicts,
                        }
                    if abs(fd["value"] - nd["value"]) > 1e-4:
                        clashes.append(_make_length_clash(
                            fd["bid"], label, f"edge {fd['kind']}", fd["value"], nd["value"]))
                        dressup_overrides[(fd["bid"], fd["kind"])] = (nd["name"], fd["prop"], fd["value"])

        # Build merged ops: NEVER rewrite live_ops — always append FreeCAD's actions on top in one undo group!
        live_ops = [e["op"] for e in live_sess.applied if e["status"] == "ok"]
        appended = []
        appended_ids = []

        # 1) Boards deleted in FreeCAD (clean_delete or clash_delete): append a delete op on top.
        delete_targets = [bid for bid in sorted(fc_deleted) if bid not in napkin_deleted and bid in live_bodies]
        if delete_targets:
            del_op = {"id": new_id("delete"), "type": "delete", "targets": delete_targets}
            appended.append(del_op)
            appended_ids.append(del_op["id"])

        # 2) Boards deleted in Napkin but edited in FreeCAD: recreate them on top with FreeCAD's edits.
        revived_handled = set()
        for bid in sorted(napkin_deleted_edited):
            rev = _revive_deleted_board_ops(bid, base_ops, edited_doc, fc_ops, new_id)
            if not rev:
                return {"kind": "cannot_merge",
                        "reason": f"{_board_label(base_sess.doc, bid)} was deleted here and edited in FreeCAD; switch or stay to choose.",
                        "verdicts": fc_verdicts}
            appended.extend(rev)
            appended_ids.extend(o["id"] for o in rev)
            revived_handled.add(bid)

        # 3) Untie ops + translated FreeCAD ops (adjusted for live position, shifted faces, and dress-up clashes).
        appended.extend(untied)
        appended_ids.extend(o["id"] for o in untied)

        for op in fc_ops:
            otype = op["type"]
            # Skip ops for boards already handled by revival or deletion.
            op_bid = op.get("body") or op.get("object_id") or (op.get("face", {}).get("body") if isinstance(op.get("face"), dict) else "")
            if not op_bid and isinstance(op.get("targets"), list) and op["targets"]:
                first_t = op["targets"][0]
                op_bid = first_t.get("body", "") if isinstance(first_t, dict) else first_t
            if op_bid in revived_handled or op_bid in fc_deleted:
                continue
            if otype in ("fillet", "chamfer") and (op_bid, otype) in dressup_overrides:
                nk_name, prop, fc_val = dressup_overrides[(op_bid, otype)]
                pe = {"id": new_id("property_edit"), "type": "property_edit", "body": op_bid,
                      "object": nk_name, "property": prop, "value": f"{fc_val} mm", "mode": "value"}
                appended.append(pe)
                appended_ids.append(pe["id"])
                continue
            if otype == "move" and len(op.get("targets", [])) == 1:
                bid = op["targets"][0]
                lb, eb = live_bodies.get(bid), edited_bodies.get(bid)
                if lb is not None and eb is not None:
                    delta = [round(y - x, 6) for x, y in zip(lb.Placement.Base, eb.Placement.Base)]
                    if all(abs(d) < 1e-6 for d in delta):
                        continue  # Already at FreeCAD's position.
                    op = dict(op, vector=delta)
            elif otype == "hole" and isinstance(op.get("face"), dict):
                f = op["face"]
                bid = f.get("body", "")
                bb, lb = base_bodies.get(bid), live_bodies.get(bid)
                if bb is not None and lb is not None:
                    nv = V(*f["normal"]).normalize()
                    pt = V(*f["point"])
                    live_hits = [fc for fc in lb.Shape.Faces
                                 if is_flat(fc)
                                 and fc.normalAt(0, 0).dot(nv) > 0.999]
                    if live_hits:
                        best = max(live_hits, key=lambda fc: fc.CenterOfMass.dot(nv))
                        shift = (best.CenterOfMass - pt).dot(nv)
                        if abs(shift) > 1e-3:
                            d = nv * shift
                            op = dict(op, face=dict(f, point=list(pt + d)),
                                      center=list(V(*op["center"]) + d))
            appended.append(op)
            appended_ids.append(op["id"])

        merged_ops = live_ops + appended

        # Dry-run verify the merged ops in a scratch session (G09, requirement 7).
        def dry_run():
            sess = Session(None)
            sess.ids = type(live_sess.ids)()
            sess.ids.owners = dict(live_sess.ids.owners)
            sess.ids.reserved = set(reserved) | set(new_id.made)
            sess.sync(merged_ops)
            return sess

        verify = dry_run()
        # FreeCAD's length is the whole board's: what Napkin pulled off the end that moved rides on it (H785), so the
        # length FreeCAD gave the step under it is less by that much. Napkin's own actions stay as they were made.
        fitted = {}
        if all(e["status"] == "ok" for e in verify.applied):
            for bid, ax, change, want in both_sized:
                board = verify.model.bodies().get(bid)
                op = _length_edit_along(appended, base_sess.doc, bid, change)
                over = _local_extents(board)[ax] - want if board is not None else 0.0
                if op is None or abs(over) <= 1e-3:
                    continue
                left = round(float(op["value"].split()[0]) - over, 6)
                if left <= 1e-3:
                    label = _board_label(base_sess.doc, bid)
                    return {"kind": "cannot_merge", "verdicts": fc_verdicts,
                            "reason": f"{label} is {want:g} mm in FreeCAD, and what you added to it here is already longer "
                                      f"than that. Switch or stay to choose."}
                fitted[op["id"]] = dict(op, value=f"{left} mm")
        if fitted:
            appended = [fitted.get(o["id"], o) for o in appended]
            merged_ops = live_ops + appended
            verify.close()
            verify = dry_run()
        if any(e["status"] != "ok" for e in verify.applied):
            bad_ops = [(e["op"].get("type"), e.get("message")) for e in verify.applied if e["status"] != "ok"]
            return {"kind": "cannot_merge",
                    "reason": f"FreeCAD's changes couldn't be replayed on top of yours: {str(bad_ops[0][1] or bad_ops[0][0])}",
                    "verdicts": fc_verdicts}

        # What was read from FreeCAD must rebuild FreeCAD's boards from the version it opened, as a reload checks.
        differs = _rebuilt_differs(base_sess, [op for op in base_ops if op["id"] not in fc_removed] + untied + fc_ops,
                                   edited_model)
        if differs:
            bid, why = differs
            what = (f"{_board_label(edited_doc, bid)} differs from FreeCAD's when Napkin rebuilds FreeCAD's changes"
                    if bid else f"Napkin can't rebuild FreeCAD's changes exactly ({why})")
            return {"kind": "cannot_merge", "verdicts": fc_verdicts,
                    "reason": f"{what}, so it won't guess. Switch or stay to choose."}

        changed_boards = sorted({c["bid"] for c in fc_keys.values() if c.get("bid")} | set(fc_deleted))
        return {
            "kind": "clash" if clashes else "clean_merge",
            "clashes": clashes,
            "merged_ops": merged_ops,
            "fc_ids": appended_ids,
            "removed": [],
            "tie_notes": [o["note"] for o in overrides],
            "changed_boards": changed_boards,
            "verdicts": fc_verdicts,
        }
    except Exception as e:
        print(f"WORKER analyze_both_changed failed: {type(e).__name__}: {e}", flush=True)
        return {"kind": "cannot_merge",
                "reason": f"Napkin couldn't compare the two versions: {e}"}
    finally:
        if verify is not None:
            verify.close()
        if base_sess is not None:
            base_sess.close()
        if keep_active:
            App.setActiveDocument(keep_active)
