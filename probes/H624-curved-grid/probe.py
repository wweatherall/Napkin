"""H624: a grid on a curved face by arc length. Run: python3 tools/freecad_probe.py probes/H624-curved-grid/probe.py
Builds the bundle's arc-topped board (2026-12-17 222446: arc (0,0)-(762,269.487)-(1524,0) in YZ, pulled 609.6 along X),
finds its curved face, lays the proposed grid, and checks every grid point sits ON the real face and what FreeCAD
offers (Surface type, parameters, normalAt, Curve.length / parameterAtDistance). Writes results.json beside it."""
import json, math, os
import FreeCAD as App, Part
V = App.Vector
OUT = os.path.join(os.environ.get("WORKTREE", "."), "probes/H624-curved-grid")
STEP = 50.0                                 # mm: the grid step in use (Inference.grid)

arc = Part.Arc(V(0, 0, 0), V(0, 762, 269.487), V(0, 1524, 0))
prof = Part.Wire([arc.toShape(), Part.makeLine(V(0, 1524, 0), V(0, 0, 0))])
board = Part.Face(prof).extrude(V(609.6, 0, 0))
curved = [f for f in board.Faces if f.Surface.TypeId != "Part::GeomPlane"]
face = curved[0]
surf = face.Surface
res = {"surface": surf.TypeId, "radius": getattr(surf, "Radius", None), "axis": list(surf.Axis) if hasattr(surf, "Axis") else None}

# The grid: s = arc length along the profile from the face's own edge, t = distance along the straight direction.
# Generic for any extruded profile: the profile is the face's edge that is not straight.
edges = [e for e in face.Edges if e.Curve.TypeId != "Part::GeomLine"]
prof_e = edges[0]                           # one of the two arcs (x=0 and x=609.6): the profile
lines = [e for e in face.Edges if e.Curve.TypeId == "Part::GeomLine"]
ext = max(lines, key=lambda e: e.Length)    # a generator: the straight direction
L, W = prof_e.Length, ext.Length
res["arc_length"], res["extrusion"] = L, W
p0 = prof_e.valueAt(prof_e.FirstParameter)
ed = ext.valueAt(ext.LastParameter) - ext.valueAt(ext.FirstParameter)
ed = ed.normalize()
# put the profile at the face's own x-min end, so t counts from that edge
if prof_e.CenterOfMass.x > 1: prof_e = [e for e in edges if e.CenterOfMass.x < 1][0]; p0 = prof_e.valueAt(prof_e.FirstParameter)
if p0.y > 762: p0 = prof_e.valueAt(prof_e.LastParameter); rev = True
else: rev = False
pts = []
s = 0.0
while s <= L + 1e-6:
    d = L - s if rev else s
    u = prof_e.getParameterByLength(d)
    base = prof_e.valueAt(u)
    t = 0.0
    while t <= W + 1e-6:
        q = base + ed * t
        pts.append((s, t, q))
        t += STEP
    s += STEP
worst = 0.0; nrm = []
for s, t, q in pts:
    d = face.distToShape(Part.Vertex(q))[0]
    worst = max(worst, d)
    u, v = surf.parameter(q)
    n = face.normalAt(u, v)
    nrm.append([round(n.x, 4), round(n.y, 4), round(n.z, 4)])
res["points"] = len(pts); res["max_distance_off_face_mm"] = worst
# chord spacing: neighbouring grid points along s are STEP apart on the wood (arc), a bit less as a straight chord
a, b = pts[0][2], pts[int(W // STEP) + 1][2]
res["chord_between_neighbours_mm"] = (a - b).Length
# versus plan snapping (what flat-face on_grid does to a cylinder): y on a STEP grid, z follows the surface
plan = []
y = 0.0
while y <= 1524:
    z = None
    sec = face.section(Part.makePlane(1, 1, V(300, y, -10), V(0, 1, 0)).Faces[0]) if False else None
    plan.append(y); y += STEP
R = surf.Radius; cz = surf.Center.z; cy = surf.Center.y
zs = [cz + math.sqrt(R * R - (yy - cy) ** 2) for yy in plan]
along = [math.hypot(plan[i + 1] - plan[i], zs[i + 1] - zs[i]) for i in range(len(plan) - 1)]
res["plan_snap_spacing_on_wood_mm"] = {"min": min(along), "max": max(along), "first": along[0], "mid": along[len(along) // 2]}
res["arc_snap_spacing_on_wood_mm"] = STEP
# FreeCAD natives
res["natives"] = {"face.Surface": surf.TypeId, "face.normalAt(u,v)": nrm[0], "Curve.length": prof_e.Length,
                  "Edge.getParameterByLength": True, "face.ParameterRange": list(face.ParameterRange),
                  "face.Surface.parameter(point)": list(surf.parameter(pts[7][2])), "face.Area": face.Area,
                  "isinstance": [e.Curve.TypeId for e in face.Edges]}
json.dump({"res": res, "points": [[round(s, 3), round(t, 3), [round(c, 3) for c in q]] for s, t, q in pts],
           "normals": nrm, "plan_y": plan, "plan_z": zs}, open(os.path.join(OUT, "results.json"), "w"))
print(json.dumps(res, indent=1, default=str), flush=True)
