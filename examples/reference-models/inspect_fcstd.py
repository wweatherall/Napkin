"""Print how a FreeCAD file is built: its tree, sketches, expressions, spreadsheet aliases, links and joints.

Run with FreeCAD's command-line program, naming the file in FCSTD:
    FCSTD=examples/reference-models/3-reused-components/Lumber_coffee_table.FCStd \
        /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd examples/reference-models/inspect_fcstd.py
Read-only: it opens and recomputes the document in memory and never saves it.
"""
import collections
import os

import FreeCAD as App

doc = App.openDocument(os.environ["FCSTD"])
doc.recompute()


def linked(o):
    lo = o.LinkedObject
    return lo[0] if isinstance(lo, tuple) else lo


def describe(o):
    kind = o.TypeId.split("::")[-1]
    text = f"{o.Label} [{kind}{' ' + o.Name if o.Name != o.Label else ''}]"
    if o.TypeId == "App::Link":
        lo = linked(o)
        text += f" -> {lo.Label if lo else None}"
    elif o.TypeId == "Sketcher::SketchObject":
        support = getattr(o, "AttachmentSupport", None) or getattr(o, "Support", None)
        on = [s[0].Label for s in support] if support else None
        text += (f" geometry={o.GeometryCount} constraints={o.ConstraintCount}"
                 f" fully_constrained={getattr(o, 'FullyConstrained', '?')} on={on} map={o.MapMode}")
    elif o.TypeId.startswith("PartDesign::") and getattr(o, "Profile", None):
        text += f" profile={o.Profile[0].Label} type={getattr(o, 'Type', '')}"
    elif getattr(o, "JointType", None):
        refs = [getattr(o, n, None) for n in ("Reference1", "Reference2")]
        text += f" {o.JointType} " + " | ".join(f"{r[0].Label}:{r[1]}" for r in refs if r)
    return text


seen = set()


def walk(o, depth=0):
    print("  " * depth + "- " + describe(o))
    if o.Name in seen:
        return
    seen.add(o.Name)
    for child in getattr(o, "Group", []):
        walk(child, depth + 1)


print("file:", doc.FileName)
print("broken after recompute:", [o.Label for o in doc.Objects if "Invalid" in o.State or "Error" in o.State])
print("object types:", collections.Counter(o.TypeId for o in doc.Objects).most_common())
print("tree:")
for root in doc.RootObjects:
    walk(root)
origin_types = ("App::Origin", "App::Line", "App::Plane", "App::Point")
loose = [o.Label for o in doc.Objects if o.Name not in seen and o.TypeId not in origin_types]
print("objects in no group:", loose)
print("expressions:")
for o in doc.Objects:
    for prop, expr in o.ExpressionEngine:
        print(f"  {o.Label}.{prop} = {expr}")
for o in doc.Objects:
    if o.TypeId == "Spreadsheet::Sheet":
        cells = [(c, o.getAlias(c), o.get(c)) for c in o.getUsedCells() if o.getAlias(c)]
        print(f"spreadsheet {o.Label}:", cells)
links = [o for o in doc.Objects if o.TypeId == "App::Link"]
print("links per target:", collections.Counter(linked(o).Label for o in links if linked(o)).most_common())
for o in doc.Objects:
    if o.TypeId in ("PartDesign::Body", "App::Part", "Part::Feature"):
        shape = o.Shape
        box = shape.BoundBox
        print(f"shape {o.Label}: solids={len(shape.Solids)} volume={shape.Volume:.0f} mm3"
              f" box={box.XLength:.1f} x {box.YLength:.1f} x {box.ZLength:.1f} valid={shape.isValid()}")
