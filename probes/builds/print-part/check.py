#!/usr/bin/env python3
"""Check an exported 3MF: objects, open or doubled edges, connected pieces, outside sizes, volume (H780)."""
import sys, zipfile, collections
import xml.etree.ElementTree as ET

ns = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
with zipfile.ZipFile(sys.argv[1]) as z:
    model = next(n for n in z.namelist() if n.endswith(".model"))
    root = ET.fromstring(z.read(model))
print("unit:", root.get("unit", "millimeter"))
for obj in root.iter(ns + "object"):
    verts = [tuple(float(v.get(a)) for a in "xyz") for v in obj.iter(ns + "vertex")]
    tris = [tuple(int(t.get(a)) for a in ("v1", "v2", "v3")) for t in obj.iter(ns + "triangle")]
    if not tris:
        continue
    key = {}
    same = [key.setdefault(tuple(round(c, 5) for c in v), len(key)) for v in verts]   # weld coincident points
    edges = collections.Counter()
    parent = list(range(len(key)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    volume = 0.0
    for t in tris:
        a, b, c = (same[i] for i in t)
        for u, v in ((a, b), (b, c), (c, a)):
            edges[(u, v)] += 1
            parent[find(u)] = find(v)
        p, q, r = (verts[i] for i in t)
        volume += (p[0] * (q[1] * r[2] - q[2] * r[1]) - p[1] * (q[0] * r[2] - q[2] * r[0])
                   + p[2] * (q[0] * r[1] - q[1] * r[0])) / 6.0
    bad = sum(1 for (u, v), n in edges.items() if n != 1 or edges[(v, u)] != 1)
    lo = [min(v[i] for v in verts) for i in range(3)]
    hi = [max(v[i] for v in verts) for i in range(3)]
    print("object %s %r: %d triangles, %d unmatched edges, %d piece(s)" % (
        obj.get("id"), obj.get("name"), len(tris), bad, len({find(i) for i in range(len(key))})))
    print("  size %.2f x %.2f x %.2f, volume %.1f mm3" % (*[h - l for l, h in zip(lo, hi)], volume))
