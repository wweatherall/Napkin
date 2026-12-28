"""H871: what a coarser mesh sag would save on big balls (`common.MESH_SAG_MAX` is 0.5 mm): triangles, time, bytes sent, and
how far a pick on the mesh is from the real ball. Balls whole; then his ball's cut in the half-turned board."""
import math, os, sys, time
sys.path.insert(0, os.getcwd() + "/worker")
import FreeCAD as App, Part
for d in (200, 750, 1500, 3000, 6000, 12782.8):
    ball = Part.makeSphere(d / 2)
    for share in (None, 1 / 3000, 1 / 6000):
        sag = 0.5 if share is None else max(0.5, d * share)
        if d < 1500: sag = max(0.1, d / 1500 * .5) if share is None else sag
        if share is not None and sag <= 0.5: continue
        b = ball.copy(); t = time.process_time(); pts, tri = b.tessellate(sag); cpu = time.process_time() - t
        off = max(d / 2 - ((pts[i] + pts[j] + pts[k]) * (1 / 3)).Length for i, j, k in tri[:: max(1, len(tri) // 3000)])
        print("PROBE ball %6.0f mm across, sag %.2f: %6d triangles, %4.0f ms CPU, %5.1f MB, a pick up to %.2f mm inside" % (
            d, sag, len(tri), 1000 * cpu, len(tri) * 72 / 1e6, off), flush=True)
