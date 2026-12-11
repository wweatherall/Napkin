"""H444: replay William's bundle (2026-12-10 224951) and show each Hole's sketch position, DepthType and the
board's front face after the pull. Run: python3 tools/freecad_probe.py probes/H444-hole-after-pull/replay.py"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "worker"))
from session import Session
ops = json.load(open(HERE / "bundle-ops.json"))["ops"]
s = Session("")
s.sync(ops)
print("statuses", [(e["id"][:4], e["status"], e.get("message", "")[:80]) for e in s.applied], flush=True)
b = s.model.body("b1_de2dd2effacdec052d4e7400e343cd41")
dfn = s.model.definition(b)
print("tip", dfn.Tip.Name, dfn.Tip.Label)
for o in dfn.Group:
    if o.TypeId.startswith("PartDesign::") or o.TypeId.startswith("Sketcher"):
        extra = ""
        if o.TypeId == "PartDesign::Hole":
            sk = o.Profile[0]
            extra = f" sketch@{tuple(round(v,1) for v in sk.Placement.Base)} n={tuple(round(v,2) for v in sk.Placement.Rotation.multVec(__import__('FreeCAD').Vector(0,0,1)))} {o.DepthType} Reversed={o.Reversed} base={o.BaseFeature.Name if o.BaseFeature else None}"
        print(" ", o.Name, o.TypeId.split('::')[1], repr(o.Label), extra)
import FreeCAD as App, Part
sh = dfn.Tip.Shape                          # body (local) coordinates, where the sketches are placed
print("local box", sh.BoundBox)
print("Pad001", dfn.getObject("Pad001").Type if hasattr(dfn.getObject("Pad001"),"Type") else "", dfn.getObject("Pad001").Length, dfn.getObject("Sketch010").Placement)
for o in dfn.Group:
    if o.TypeId != "PartDesign::Hole":
        continue
    c = o.Profile[0].Placement.Base
    probe = Part.makeCylinder(0.3, 3000, App.Vector(c.x, -1500, c.z), App.Vector(0, 1, 0))
    left = sh.common(probe)
    print(o.Name, o.Label, o.DepthType, "material left on its axis (y ranges):",
          [(round(x.BoundBox.YMin, 1), round(x.BoundBox.YMax, 1)) for x in left.Solids])
print("BODY placement", dfn.Placement, "board placement", b.Placement)
for n in ("Pad", "Hole007", "Pad001", "Hole008"):
    o = dfn.getObject(n)
    print("SHAPE", n, "vol", round(o.Shape.Volume), "box", o.Shape.BoundBox, "placement", o.Shape.Placement)
sk = dfn.getObject("Sketch010")
print("PADSKETCH", sk.Shape.BoundBox, "Reversed", dfn.getObject("Pad001").Reversed, "Type", dfn.getObject("Pad001").Type, "Dir", dfn.getObject("Pad001").Direction if hasattr(dfn.getObject("Pad001"), "Direction") else None)
h8 = dfn.getObject("Hole008").Shape
print("TIGHT Hole008 optimal box", h8.optimalBoundingBox(), "inside Pad001:", h8.cut(dfn.getObject("Pad001").Shape).Volume < 1e-3)
c = dfn.getObject("Hole008").Profile[0].Placement.Base
axis = Part.makeCylinder(0.3, 3000, App.Vector(c.x, -1500, c.z), App.Vector(0, 1, 0))
print("TIGHT material left on Hole008's axis", round(h8.common(axis).Volume, 3))
