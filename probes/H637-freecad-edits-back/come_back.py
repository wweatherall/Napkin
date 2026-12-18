"""Reading a FreeCAD-edited project file back as Napkin actions: diff the file against what Napkin wrote, then
translate each change into ops Napkin already has (property_edit, rename, move, hole, fillet, rect + push_pull,
taking an op out). What has no op is reported as 'native only' (kept as FreeCAD's features, outside history) and
what can't be read is 'flag'.

diff(written_path, edited_path) -> changes; translate(changes, ...) -> (ops, verdicts)."""
import FreeCAD as App

V = App.Vector
SKIP = {"Shape", "ExpressionEngine", "Label2", "Visibility", "_ElementMapVersion", "AddSubShape", "PreviewShape",
        "SuppressedShape", "InternalShape", "ShapeMaterial", "_GroupTouched", "_ExternalGeoVersion", "ExternalGeo",
        "Geometry", "Constraints", "Group", "Tip", "Origin", "OutList", "FullyConstrained", "ElementMap"}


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


def _bid(doc):
    bodies = [o for o in doc.Objects if o.TypeId == "PartDesign::Body"]
    return getattr(bodies[0], "BodyId", "") if len(bodies) == 1 else ""


def _feature_of(doc, sk):
    for o in doc.Objects:
        prof = getattr(o, "Profile", None)
        if prof is not None and (prof == sk or (isinstance(prof, tuple) and prof and prof[0] == sk)):
            return o
    return None


def translate(changes, written, edited, world, ops, new_id):
    """ops for the changes in one part file. `world`: the placement taking the part file's coordinates to the
    model's (the board's link). `ops`: the model's op list, to find and take out an op. Returns
    (new_ops, removed_op_ids, verdicts [(change, verdict, why)])."""
    bid = _bid(edited)
    new_ops, removed, verdicts = [], set(), []
    added = {name for kind, name, _ in changes if kind == "added"}
    done = set()
    for ch in changes:
        kind, name, detail = ch
        if name in done:
            continue
        if kind == "constraint":
            cname, old, new = detail
            if not cname:
                verdicts.append((ch, "native only", "an unnamed constraint: Napkin names the ones it edits"))
                continue
            new_ops.append(dict(id=new_id(), type="property_edit", body=bid, object=name,
                                property=f"Constraints.{cname}", value=f"{new} mm", mode="value"))
            verdicts.append((ch, "op", "property_edit on the sketch's named constraint"))
        elif kind == "changed":
            obj = edited.getObject(name)
            for prop, (old, new) in sorted(detail.items()):
                if obj.TypeId == "PartDesign::Body" and prop == "Label":
                    new_ops.append(dict(id=new_id(), type="rename", kind="board", object_id=bid, label=new))
                    verdicts.append((ch, "op", "rename"))
                elif prop in ("Length", "Radius", "Size", "Depth", "Diameter") and isinstance(new, float):
                    new_ops.append(dict(id=new_id(), type="property_edit", body=bid, object=name, property=prop,
                                        value=f"{new} mm", mode="value"))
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
            elif written.getObject(name).TypeId.startswith(("App::", "Part::")):
                verdicts.append((ch, "ignored", "an origin or helper object"))
            else:
                verdicts.append((ch, "flag", "a feature Napkin didn't make a note of"))
        elif kind == "added":
            obj = edited.getObject(name)
            t = obj.TypeId
            if t == "Sketcher::SketchObject":
                continue          # read with the feature that uses it
            if t == "PartDesign::Hole":
                sk = obj.Profile[0]
                c = sk.Geometry[0]
                centre = world.multVec(sk.getGlobalPlacement().multVec(c.Center))
                normal = world.Rotation.multVec(sk.getGlobalPlacement().Rotation.multVec(V(0, 0, 1)))
                op = dict(id=new_id(), type="hole", face=dict(body=bid, normal=list(normal), point=list(centre)),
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
                pts = [world.multVec(gp.multVec(g.StartPoint)) for g in lines]
                normal = world.Rotation.multVec(gp.Rotation.multVec(V(0, 0, 1)))
                x, y = pts[1] - pts[0], pts[3] - pts[0]
                if abs(x.normalize().dot(y.normalize())) > 1e-6:
                    verdicts.append((ch, "native only", "a four-sided shape that isn't a rectangle"))
                    continue
                w, h = (pts[1] - pts[0]).Length, (pts[3] - pts[0]).Length
                if x.cross(y).dot(normal) < 0:      # Napkin's rect turns x into y about the face's normal
                    x, y, w, h = y, x, h, w
                rid = new_id()
                new_ops.append(dict(id=rid, type="rect", plane=dict(on=dict(body=bid, normal=list(normal),
                                                                            point=list(pts[0]))),
                                    x=list(x.normalize()), corner=[0, 0], size=[w, h]))
                dist = obj.Length.Value * (-1 if t == "PartDesign::Pocket" else 1)
                new_ops.append(dict(id=new_id(), type="push_pull", target=dict(rect=rid), distance=dist))
                done.add(sk.Name)
                verdicts.append((ch, "op", "rect on the face + push_pull"))
            elif t == "PartDesign::Fillet":
                base, subs = obj.Base
                targets = []
                for s in subs:
                    e = base.Shape.getElement(s)
                    targets.append(dict(body=bid, a=list(world.multVec(e.Vertexes[0].Point)),
                                        b=list(world.multVec(e.Vertexes[-1].Point))))
                new_ops.append(dict(id=new_id(), type="fillet", targets=targets, radius=obj.Radius.Value))
                verdicts.append((ch, "op", "fillet on edges found by their ends"))
            elif t.startswith("App::") or t.startswith("Part::"):
                verdicts.append((ch, "ignored", "an origin or helper object"))
            else:
                verdicts.append((ch, "native only", f"Napkin has no action for {t}"))
    # the sketches of added features that were read stay quiet; any other added sketch is reported
    for kind, name, detail in changes:
        if kind == "added" and detail == "Sketcher::SketchObject" and name not in done:
            if _feature_of(edited, edited.getObject(name)) is None:
                verdicts.append(((kind, name, detail), "native only", "a sketch no feature uses"))
    return new_ops, removed, verdicts


def assembly_moves(written, edited, new_id):
    """A Link moved in the Assembly: a move op (rotations are reported, not translated, in the probe)."""
    a = {getattr(o, "NapkinBoard", ""): o.Placement for o in written.Objects if getattr(o, "NapkinBoard", "")}
    ops, verdicts = [], []
    for o in edited.Objects:
        bid = getattr(o, "NapkinBoard", "")
        if not bid or bid not in a or a[bid].isSame(o.Placement, 1e-9):
            continue
        if not a[bid].Rotation.isSame(o.Placement.Rotation, 1e-9):
            verdicts.append((("changed", o.Name, "Placement"), "flag", "a turn: rotate op not tried in the probe"))
            continue
        d = o.Placement.Base - a[bid].Base
        ops.append(dict(id=new_id(), type="move", targets=[bid], vector=list(d)))
        verdicts.append((("changed", o.Name, "Placement"), "op", "move"))
    return ops, verdicts
