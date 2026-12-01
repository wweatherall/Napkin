"""Print every object in a .FCStd and every property on it that places geometry (H270).
Run: FCSTD=<file> freecadcmd dump.py   (works on a copy; never saves)."""
import os
import FreeCAD as App

MOVERS = ("Placement", "AttachmentOffset", "MapMode", "AttachmentSupport", "Support", "LinkPlacement",
          "LinkTransform", "Origin", "Step", "Span", "Count", "Dir", "DirMode", "LengthFwd", "LengthRev",
          "Base", "Normal", "Offset")


def fmt(v):
    if isinstance(v, App.Placement):
        b, r = v.Base, v.Rotation
        ypr = r.toEuler()
        rot = "" if r.isIdentity() else f" rot(ypr)={tuple(round(a, 3) for a in ypr)}"
        return f"({b.x:g}, {b.y:g}, {b.z:g}){rot}"
    if isinstance(v, App.Vector):
        return f"({v.x:g}, {v.y:g}, {v.z:g})"
    if hasattr(v, "Value"):
        return f"{v.Value:g}"
    if hasattr(v, "Name"):
        return v.Name
    return repr(v)


def dump(doc):
    for o in doc.Objects:
        parent = o.getParentGeoFeatureGroup()
        print(f"{o.Name} [{o.TypeId}] label={o.Label!r} parent={parent.Name if parent else '-'} "
              f"role={getattr(o, 'SSRole', '')!r} body={getattr(o, 'BodyId', '')!r}")
        exprs = dict((p.lstrip('.'), e) for p, e in getattr(o, "ExpressionEngine", []))
        for p in MOVERS:
            if p in o.PropertiesList:
                v = getattr(o, p)
                if p == "Base" and not isinstance(v, App.Vector):
                    continue
                if v in (None, "", []) or (p == "MapMode" and v == "Deactivated"):
                    continue
                print(f"    {p} = {fmt(v)}")
        for p, e in exprs.items():
            print(f"    expr {p} = {e}")
        shp = getattr(o, "Shape", None)
        if shp is not None and not shp.isNull() and o.TypeId in ("App::Part", "App::Link", "Part::Mirroring"):
            import Part
            bb = Part.getShape(o).BoundBox
            print(f"    world box min = ({bb.XMin:g}, {bb.YMin:g}, {bb.ZMin:g})")


if os.environ.get("FCSTD"):
    dump(App.openDocument(os.environ["FCSTD"]))
