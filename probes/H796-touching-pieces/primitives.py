"""FreeCAD booleans on a compound whose boxes touch: which native pair gives one box's own part, empty cases included."""
import FreeCAD as App, Part
V = App.Vector
doc = App.newDocument("p")
def feat(shape, n="F"):
    o = doc.addObject("Part::Feature", n); o.Shape = shape; return o
box = lambda x, w=10: Part.makeBox(w, 10, 10, V(x, 0, 0))
bitten = box(0).cut(Part.makeBox(4, 4, 20, V(3, 3, -5)))
rows = {"touching": [bitten, box(10), box(20)], "apart": [bitten, box(15)], "one left": [bitten], "overlapping": [bitten, box(8)],
        "touching, mine whole": [box(0), box(10)], "tenon": [bitten, Part.makeBox(10, 4, 4, V(10, 3, 3)), box(30)], "mine gone": [box(10), box(30)], "corner touch": [bitten, Part.makeBox(5, 5, 5, V(10, 10, 10))]}
for name, solids in rows.items():
    tip, stock = feat(Part.makeCompound(solids)), feat(box(0))
    want = round(Part.makeCompound(solids).Solids[0].Volume) if name != "mine gone" else 0
    out = {}
    c = doc.addObject("Part::Common", "C"); c.Base, c.Tool, c.Refine = tip, stock, True
    fused = doc.addObject("Part::MultiFuse", "J"); fused.Shapes = [tip]; fused.Refine = True
    d = doc.addObject("Part::Common", "D"); d.Base, d.Tool, d.Refine = fused, stock, True
    for n, shapes in (("twice", [tip, tip]), ("with itself in a compound", None)):
        if shapes is None:
            k2 = doc.addObject("Part::Compound", "K"); k2.Links = [tip]; shapes = [tip, k2]
        f2 = doc.addObject("Part::MultiFuse", "J2"); f2.Shapes = shapes; f2.Refine = True
        d2 = doc.addObject("Part::Common", "D2"); d2.Base, d2.Tool, d2.Refine = f2, stock, True
        out[n] = d2
    t = doc.addObject("Part::Cut", "T"); t.Base, t.Tool = stock, tip
    e = doc.addObject("Part::Cut", "E"); e.Base, e.Tool, e.Refine = stock, t, True
    doc.recompute()
    for k, o in (("common", c), ("fuse", fused), ("fuse+common", d), ("cut+cut", e), *[(n, o) for n, o in out.items()]):
        out[k] = (round(o.Shape.Volume), len(o.Shape.Solids), o.isValid()) if not o.Shape.isNull() else ("null", o.getStatusString())
    print("##", name, "want", want, out, flush=True)
