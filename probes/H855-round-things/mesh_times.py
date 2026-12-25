"""What a board's mesh file costs, in triangles and time, by shape. For the times before H855 run it with main's worker:
  WORKER=/path/to/main/worker python3 tools/freecad_probe.py probes/H855-round-things/mesh_times.py"""
import hashlib, os, struct, sys, time
sys.path.insert(0, os.environ.get("WORKER") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "worker"))
import Part
from FreeCAD import Vector as V
import export

sp = Part.BSplineCurve(); sp.interpolate([V(300, 0, 0), V(420, 0, 200), V(250, 0, 500), V(400, 0, 900)])
post = Part.Face(Part.Wire([sp.toShape(), Part.makePolygon([V(400, 0, 900), V(0, 0, 900), V(0, 0, 0), V(300, 0, 0)])])).revolve(V(), V(0, 0, 1), 360)
box = Part.makeBox(600, 300, 18)
soft = box.makeFillet(5, box.Edges)
for name, s in (("flat board", box), ("board with a 20 mm hole", box.cut(Part.makeCylinder(10, 18, V(300, 150, 0)))),
                ("board rounded 5 mm all round", soft), ("dowel 30 x 400", Part.makeCylinder(15, 400)),
                ("round top 1 m", Part.makeCylinder(500, 25)), ("ball 50 mm", Part.makeSphere(25)),
                ("ball 1 m", Part.makeSphere(500)), ("turned post 0.8 m across", post),
                ("loft 1 m", Part.makeLoft([Part.Wire(Part.makeCircle(r, V(0, 0, z))) for r, z in ((500, 0), (300, 400), (450, 1000))], True)),
                ("two 1 m balls' lens", Part.makeSphere(500).common(Part.makeSphere(500, V(300, 0, 0)))),
                ("ball 3 m", Part.makeSphere(1500))):
    s = s.copy(); t = time.process_time(); data = export._mesh_bytes(s); ms = 1000 * (time.process_time() - t)
    print(f"{name:30} {struct.unpack_from('<I', data, 4)[0] // 3:7d} triangles {ms:7.0f} ms  {hashlib.sha1(data).hexdigest()[:10]}", flush=True)
