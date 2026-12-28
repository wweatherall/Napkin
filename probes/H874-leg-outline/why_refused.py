"""Spin the two refused leg outlines (probes/builds/three-legged-stool/leg-refused-*.FCStd) and say how the area's rim joins.
python3 tools/freecad_probe.py probes/H874-leg-outline/why_refused.py"""
import html
import json
import os
import re
import sys
import traceback
import zipfile

ROOT = os.path.abspath(os.environ.get("NAPKIN_ROOT", os.getcwd()))
sys.path.insert(0, os.path.join(ROOT, "worker"))
import Part
import test_load
import revolve
from session import Session

LEGS = {"leg-refused-1": ((400, 0, 0), (600, 5, 0)), "leg-refused-2": ((457.2, -25.4, 0), (600, -20, 0))}


def drawing(name):
    """The leg's lines and arcs, as the file's journal has them (after the seat's dish)."""
    path = os.path.join(ROOT, "probes/builds/three-legged-stool", name + ".FCStd")
    xml = zipfile.ZipFile(path).read("Document.xml").decode()
    ops = json.loads(html.unescape(re.search(r'NapkinJournal"\s+value="([^"]*)"', xml).group(1)))["ops"]
    return ops[[o["type"] for o in ops].index("revolve") + 1:]


def look(faces, n):
    for f in faces:
        print("  piece: %d edges, area %.3f, valid %s, outer wire closed %s" % (len(f.Edges), f.Area, f.isValid(), f.OuterWire.isClosed()))
        print("  vertex tolerances", ["%.1e" % v.Tolerance for v in f.OuterWire.OrderedVertexes])
        es = f.OuterWire.OrderedEdges
        for i, e in enumerate(es):
            a, b = e, es[(i + 1) % len(es)]
            shared = any(p.isSame(q) for p in a.Vertexes for q in b.Vertexes)
            gap = min((p - q).Length for p in (a.valueAt(a.FirstParameter), a.valueAt(a.LastParameter))
                      for q in (b.valueAt(b.FirstParameter), b.valueAt(b.LastParameter)))
            print("   %-8s %-8s shares a vertex %s, curve ends apart %.2e" % (type(a.Curve).__name__, a.Orientation, shared, gap))
        rim = [e for e in f.Edges]
        print("  sortEdges chains", [len(c) for c in Part.sortEdges(rim)], "wires closed", [Part.Wire(c).isClosed() for c in Part.sortEdges(rim)],
              "edges in wire", [len(Part.Wire(c).Edges) for c in Part.sortEdges(rim)])
        w = Part.Wire(rim)
        print("  Part.Wire(face edges, unsorted): edges %d closed %s" % (len(w.Edges), w.isClosed()))
    return old(faces, n)


old = revolve.RevolveActions._outline_of
revolve.RevolveActions._outline_of = staticmethod(look)
try:
    for name, (at, area) in LEGS.items():
        ops = drawing(name)
        spin = dict(id="spin", type="revolve", kind="profile", axis=dict(point=at, direction=[1, 0, 0]), body="leg",
                    profile=dict(drawing=[o["id"] for o in ops], normal=[0, 0, 1], areas=[area]))
        print(name)
        s = Session(None)
        s.sync(ops + [spin])
        st = s.status()[-1]
        print("  ->", st["status"], st.get("message", ""), [round(b.Shape.Volume, 2) for b in s.model.bodies().values()])
except Exception:
    traceback.print_exc()
sys.stdout.flush()
