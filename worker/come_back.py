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

V = App.Vector
SKIP = {"Shape", "ExpressionEngine", "Label2", "Visibility", "_ElementMapVersion", "AddSubShape", "PreviewShape",
        "SuppressedShape", "InternalShape", "ShapeMaterial", "_GroupTouched", "_ExternalGeoVersion", "ExternalGeo",
        "Geometry", "Constraints", "Group", "Tip", "Origin", "OutList", "FullyConstrained", "ElementMap",
        "AttacherEngine"}
OP_PREFIXES = {"property_edit": "pr", "rename": "rn", "move": "mv", "rect": "r", "push_pull": "pp", "hole": "hl",
               "fillet": "fl", "untie": "ut"}
LENGTH_PROPS = ("Length", "Radius", "Size", "Depth", "Diameter")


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
            elif t == "PartDesign::Hole":
                sk = obj.Profile[0]
                c = sk.Geometry[0]
                centre = sk.getGlobalPlacement().multVec(c.Center)
                normal = sk.getGlobalPlacement().Rotation.multVec(V(0, 0, 1))
                op = dict(id=new_id("hole"), type="hole", face=dict(body=bid, normal=list(normal), point=list(centre)),
                          center=list(centre), diameter=obj.Diameter.Value)
                if obj.DepthType == "Dimension":
                    op.update(depth_type="blind", depth=obj.Depth.Value)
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
                rid = new_id("rect")
                new_ops.append(dict(id=rid, type="rect", plane=dict(on=dict(body=bid, normal=list(normal),
                                                                            point=list(pts[0]))),
                                    x=list(x.normalize()), corner=[0, 0], size=[w, h]))
                dist = obj.Length.Value * (-1 if t == "PartDesign::Pocket" else 1)
                new_ops.append(dict(id=new_id("push_pull"), type="push_pull", target=dict(rect=rid), distance=dist))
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


def come_back(sess, kept, edited, edited_model, tree=None):
    """Read FreeCAD's save (`edited`, an open document) as actions. `kept`: the entries of the journal the file
    holds. Returns None when it can't be read as Napkin's actions (or the rebuilt boards differ from FreeCAD's);
    else {"session": the scratch Session holding the rebuilt model, "ids": the new ops' IDs, "verdicts": [...]}."""
    from project_files import _same_solid
    from session import OpError, Session
    if any(e["type"] == "freecad_save" for e in kept):
        return None
    scratch = Session(None)
    keep_active = sess.doc.Name if sess.doc is not None else None
    try:
        scratch.ids = type(sess.ids)()
        scratch.ids.owners = dict(sess.ids.owners)
        scratch.ids.reserved = set(sess.ids.reserved)
        ops = [e["op"] for e in kept]
        scratch.sync(ops)
        if [e["status"] for e in scratch.applied] != ["ok"] * len(ops):
            raise OpError("the file's own actions don't replay")
        if tree and tree.get("path") == [o["id"] for o in ops]:
            scratch.tree = deepcopy(tree)       # the branches the person already had stay
        new_id = Ids(scratch.ids.reserved)
        changes = diff(scratch.doc, edited)
        new_ops, removed, verdicts = translate(changes, scratch.doc, edited, ops, new_id)
        from plane_fit import settle_outside_ties      # after the diff: what the ties move isn't FreeCAD's edit (I133)
        overrides, _ = settle_outside_ties(edited_model)
        untied = []
        for o in overrides:
            if o["tie"]:
                untied.append(dict(id=new_id("untie"), type="untie", body=o["body"], tie=o["tie"], note=o["note"]))
            for op in new_ops:       # a typed tied length breaks its own link; the history says why
                if not o["tie"] and op.get("object") == o["feature"]:
                    op["note"] = o["note"]
        if not new_ops and not removed:
            raise OpError("nothing Napkin can read")
        if any(v in ("native only", "flag") for _, v, _ in verdicts):
            bad = [(c, why) for c, v, why in verdicts if v in ("native only", "flag")]
            raise OpError(f"a change with no Napkin action: {str(bad)[:300]}")
        scratch.sync([op for op in ops if op["id"] not in removed] + untied + new_ops)
        if any(e["status"] != "ok" for e in scratch.applied):
            bad = [(e["op"], e.get("message")) for e in scratch.applied if e["status"] != "ok"]
            raise OpError(f"an action read from FreeCAD was refused: {str(bad)[:300]}")
        mine, theirs = scratch.model.bodies(), edited_model.bodies()
        if set(mine) != set(theirs):
            raise OpError("the boards differ")
        for bid, obj in theirs.items():
            if not _same_solid(edited_model.board(obj).world_shape(), scratch.model.board(mine[bid]).world_shape()):
                raise OpError(f"board {bid} differs from FreeCAD's")
        return {"session": scratch, "ids": list(new_id.made), "verdicts": verdicts, "removed": sorted(removed),
                "tie_notes": [o["note"] for o in overrides]}
    except Exception as e:
        print(f"WORKER come_back: kept as FreeCAD's: {type(e).__name__}: {e}", flush=True)
        scratch.close()
        if keep_active:
            App.setActiveDocument(keep_active)
        return None
