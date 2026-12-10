#!/usr/bin/env python3
"""H409 (T325): how fast can Napkin give a tapped hole real-looking or printable threads?

Run: python3 tools/freecad_probe.py probes/H409-thread-preview.py
Findings: docs/proposals/T325-thread-preview.md. The Godot side (shader vs polygon mesh) is
probes/H409-thread-preview/ (its README says how to run it).

Measures, in FreeCAD 1.1.4:
  1. PartDesign::Hole, ModelThread False vs True, per thread size (recompute ms, faces, tessellated triangles).
  2. 1 / 10 / 50 tapped holes in one board (one Hole on a sketch of N points), False vs True.
  3. Export-time opt-in: flip ModelThread True only for export, export STEP and a 0.1 mm mesh, flip back.
  4. Polygon threads in plain Python/numpy: a helical V-thread as a displaced cylinder (radius = profile of
     (z - pitch * turn)), watertight by construction, for 1 / 10 / 50 holes; then two ways to get a printable mesh:
       a. two shells: board bored to the major diameter + a threaded ring per hole (slicers union shells);
       b. one shell: the board's mesh (tap-drill hole, as Napkin keeps it) minus a threaded plug, Mesh.difference.
Nothing in Napkin changes; every document is closed at the end.
"""
import math
import os
import tempfile
import time

import FreeCAD as App
import Mesh
import Part
import numpy as np
import functools
import builtins

print = functools.partial(builtins.print, flush=True)   # freecadcmd loses buffered output if it crashes

V = App.Vector
DEPTH = 12.0                      # blind tapped depth for every hole (mm)
BOARD_H = 20.0
SIZES = [("ISO", "M3x0.5", 3.0, 0.5), ("ISO", "M6x1.0", 6.0, 1.0), ("ISO", "M10x1.5", 10.0, 1.5),
         ("UNC", "1/4", 6.35, 25.4 / 20)]
ROWS = []                         # (section, label, value) for the closing table


def ms(t0):
    return (time.perf_counter() - t0) * 1000.0


def row(section, label, value):
    ROWS.append((section, label, value))
    print(f"  {label}: {value}")


# ---------- FreeCAD side ----------

def make_board(doc, w, d, h=BOARD_H):
    body = doc.addObject("PartDesign::Body", "Board")
    sk = doc.addObject("Sketcher::SketchObject", "Board_sketch")
    pts = [V(0, 0, 0), V(w, 0, 0), V(w, d, 0), V(0, d, 0)]
    for i in range(4):
        sk.addGeometry(Part.LineSegment(pts[i], pts[(i + 1) % 4]), False)
    body.addObject(sk)
    pad = body.newObject("PartDesign::Pad", "Board_pad")
    pad.Profile = sk
    pad.Length = h
    doc.recompute()
    return body


def grid_points(n, spacing=20.0):
    cols = math.ceil(math.sqrt(n))
    return [V(spacing * (1 + i % cols), spacing * (1 + i // cols), 0) for i in range(n)]


def tapped_holes(doc, body, points, family, size):
    """One placed sketch of points on the top face, one tapped PartDesign::Hole (as H399 recommends)."""
    sk = doc.addObject("Sketcher::SketchObject", "Hole_sketch")
    for p in points:
        sk.addGeometry(Part.Point(p), False)
    sk.Placement = App.Placement(V(0, 0, BOARD_H), App.Rotation())
    body.addObject(sk)
    hole = body.newObject("PartDesign::Hole", "Tapped hole")
    hole.Profile = sk
    types = hole.getEnumerationsOfProperty("ThreadType")
    hole.ThreadType = next(t for t in types if t.startswith(family))
    sizes = hole.getEnumerationsOfProperty("ThreadSize")
    hole.ThreadSize = next(s for s in sizes if s == size or s.startswith(size + " ") or s.startswith(size + "x")
                           or s.startswith(size))
    hole.Threaded = True
    hole.DepthType = "Dimension"
    hole.Depth = DEPTH
    hole.DrillPoint = "Flat"
    hole.ModelThread = False
    doc.recompute()
    return hole


def timed_recompute(doc, hole, model_thread):
    hole.ModelThread = model_thread
    t0 = time.perf_counter()
    doc.recompute()
    return ms(t0)


def tri_count(shape, deflection=0.1):
    t0 = time.perf_counter()
    _, tris = shape.tessellate(deflection)
    return len(tris), ms(t0)


def section_sizes():
    print("\n=== 1. One tapped hole per size: ModelThread False vs True ===")
    for family, size, _, _ in SIZES:
        doc = App.newDocument("H409_size")
        body = make_board(doc, 40, 40)
        hole = tapped_holes(doc, body, [V(20, 20, 0)], family, size)
        label = f"{hole.ThreadType} {hole.ThreadSize}"
        for mt in (False, True):
            dt = timed_recompute(doc, hole, mt)
            tris, tms = tri_count(hole.Shape)
            row("1", f"{label} ModelThread={mt}",
                f"recompute {dt:.1f} ms, {len(hole.Shape.Faces)} faces, {tris} tris at 0.1 mm "
                f"(tessellate {tms:.0f} ms), valid={hole.Shape.isValid()}")
        App.closeDocument(doc.Name)


def section_counts():
    print("\n=== 2. N tapped M6 holes in one board (one Hole, N points) ===")
    for n in (1, 10, 50):
        doc = App.newDocument("H409_count")
        side = 20.0 * (math.ceil(math.sqrt(n)) + 1)
        body = make_board(doc, side, side)
        hole = tapped_holes(doc, body, grid_points(n), "ISO", "M6x1.0")
        f = timed_recompute(doc, hole, False)
        t = timed_recompute(doc, hole, True)
        tris, _ = tri_count(hole.Shape)
        row("2", f"{n} holes", f"ModelThread False {f:.1f} ms, True {t:.0f} ms ({t / n:.0f} ms/hole), "
                               f"{tris} tris, valid={hole.Shape.isValid()}")
        App.closeDocument(doc.Name)


def section_export_opt_in(tmp):
    print("\n=== 3. Export-time opt-in: True only while exporting, then back ===")
    for n in (1, 10, 50):
        doc = App.newDocument("H409_export")
        side = 20.0 * (math.ceil(math.sqrt(n)) + 1)
        body = make_board(doc, side, side)
        hole = tapped_holes(doc, body, grid_points(n), "ISO", "M6x1.0")
        t0 = time.perf_counter()
        on = timed_recompute(doc, hole, True)
        t1 = time.perf_counter()
        hole.Shape.exportStep(os.path.join(tmp, f"export_{n}.step"))
        step = ms(t1)
        t2 = time.perf_counter()
        m = Mesh.Mesh(hole.Shape.tessellate(0.1))
        m.write(os.path.join(tmp, f"export_{n}.stl"))
        stl = ms(t2)
        off = timed_recompute(doc, hole, False)
        total = ms(t0)
        row("3", f"{n} holes", f"flip on {on:.0f} ms + STEP {step:.0f} ms + STL {stl:.0f} ms + flip back {off:.1f} ms "
                               f"= {total:.0f} ms; STL solid={m.isSolid()}, {m.CountFacets} facets")
        App.closeDocument(doc.Name)


# ---------- polygon threads (numpy) ----------

def iso_radius(u, D, P):
    """Radius of the internal thread's void at axial phase u (mm, any real): ISO 68-1 basic profile.
    Crest of the nut's thread (flat P/4 wide) at the minor radius, root (flat P/8) at the major radius,
    60-degree flanks between. UNC/UNF share this profile."""
    H = math.sqrt(3) / 2 * P
    r_min, r_maj = D / 2 - 5 * H / 8, D / 2
    u = np.mod(u, P)
    d = np.abs(u - P / 2)                     # 0 at the root's middle, P/2 at the crest's middle
    t = np.clip((d - P / 16) / (5 * P / 16), 0.0, 1.0)
    return r_maj - t * (r_maj - r_min)


def thread_surface(D, P, z0, z1, n_theta=48, per_pitch=16):
    """Grid of points on the threaded surface (rows along z, columns around): shape (nz+1, n_theta, 3)."""
    nz = max(1, math.ceil((z1 - z0) / P * per_pitch))
    th = np.linspace(0, 2 * math.pi, n_theta, endpoint=False)
    z = np.linspace(z0, z1, nz + 1)
    Z, TH = np.meshgrid(z, th, indexing="ij")
    R = iso_radius(Z - P * TH / (2 * math.pi), D, P)
    return np.stack([R * np.cos(TH), R * np.sin(TH), Z], axis=-1)


def grid_quads(rows, cols, base=0, flip=False):
    """Triangles joining a (rows x cols) vertex grid, wrapping around in cols."""
    i = np.arange(rows - 1)[:, None]
    j = np.arange(cols)[None, :]
    a = base + i * cols + j
    b = base + i * cols + (j + 1) % cols
    c = a + cols
    d = b + cols
    t1 = np.stack([a, b, d], -1).reshape(-1, 3)
    t2 = np.stack([a, d, c], -1).reshape(-1, 3)
    tris = np.concatenate([t1, t2])
    return tris[:, ::-1] if flip else tris


def threaded_plug(D, P, z0, z1, **kw):
    """Closed solid of the void a tap leaves: threaded side, flat ends (fans to the axis). Outward normals."""
    S = thread_surface(D, P, z0, z1, **kw)
    rows, cols = S.shape[:2]
    pts = S.reshape(-1, 3)
    bot, top = len(pts), len(pts) + 1
    pts = np.vstack([pts, [[0, 0, z0], [0, 0, z1]]])
    j = np.arange(cols)
    side = grid_quads(rows, cols)
    fb = np.stack([np.full(cols, bot), (j + 1) % cols, j], -1)
    last = (rows - 1) * cols
    ft = np.stack([np.full(cols, top), last + j, last + (j + 1) % cols], -1)
    return pts, np.concatenate([side, fb, ft])


def threaded_ring(D, P, z0, z1, r_out, **kw):
    """Closed solid between the threaded surface (inside) and a cylinder r_out (outside). Outward normals."""
    S = thread_surface(D, P, z0, z1, **kw)
    rows, cols = S.shape[:2]
    O = S.copy()
    ang = np.arctan2(S[..., 1], S[..., 0])
    O[..., 0], O[..., 1] = r_out * np.cos(ang), r_out * np.sin(ang)
    n = rows * cols
    pts = np.vstack([S.reshape(-1, 3), O.reshape(-1, 3)])
    inner = grid_quads(rows, cols, 0, flip=True)
    outer = grid_quads(rows, cols, n)
    j = np.arange(cols)
    k = (j + 1) % cols
    last = (rows - 1) * cols
    bottom = np.concatenate([np.stack([j, n + j, n + k], -1), np.stack([j, n + k, k], -1)])
    top = np.concatenate([np.stack([last + j, last + k, n + last + k], -1),
                          np.stack([last + j, n + last + k, n + last + j], -1)])
    return pts, np.concatenate([inner, outer, bottom[:, ::-1], top[:, ::-1]])


def watertight(tris):
    """Every undirected edge used exactly twice and every directed edge once (closed, consistently oriented)."""
    e = np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
    directed = np.unique(e, axis=0)
    undirected, counts = np.unique(np.sort(e, axis=1), axis=0, return_counts=True)
    return bool(len(directed) == len(e) and np.all(counts == 2))


def signed_volume(pts, tris):
    a, b, c = pts[tris[:, 0]], pts[tris[:, 1]], pts[tris[:, 2]]
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6)


def to_facets(pts, tris, offset=(0, 0, 0)):
    p = pts + np.asarray(offset)
    return p[tris].tolist()


def write_stl(path, tris):
    """Binary STL straight from an (N, 3, 3) array: what an export would write, no FreeCAD Mesh in between."""
    tris = np.asarray(tris, dtype=np.float32)
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    rec = np.zeros(len(tris), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"], rec["v"] = n, tris
    with open(path, "wb") as fh:
        fh.write(b"H409 thread probe".ljust(80, b" "))
        fh.write(np.uint32(len(tris)).tobytes())
        fh.write(rec.tobytes())


def section_polygon(tmp):
    print("\n=== 4. Polygon threads (numpy) ===")
    D, P = 6.0, 1.0
    r_maj = D / 2
    for n_theta, per_pitch in ((32, 8), (48, 16), (96, 32)):
        pts, tris = threaded_plug(D, P, BOARD_H - DEPTH, BOARD_H + 0.5, n_theta=n_theta, per_pitch=per_pitch)
        exact = None
        # Exact void volume: profile mean radius^2 over a pitch, times pi times length.
        u = np.linspace(0, P, 20001)
        exact = math.pi * float(np.mean(iso_radius(u, D, P) ** 2)) * (DEPTH + 0.5)
        vol = signed_volume(pts, tris)
        row("4a", f"M6 plug n_theta={n_theta}, {per_pitch}/pitch",
            f"{len(tris)} tris, watertight={watertight(tris)}, volume {vol:.2f} vs exact {exact:.2f} mm^3 "
            f"({100 * (vol - exact) / exact:+.2f}%)")

    # Viewport-only surface (no caps): what Godot would draw in place of the bore.
    for n in (1, 20, 100):
        t0 = time.perf_counter()
        for _ in range(n):
            S = thread_surface(D, P, BOARD_H - DEPTH, BOARD_H)
            grid_quads(*S.shape[:2])
        row("4b", f"preview surfaces x{n} (numpy)", f"{ms(t0):.1f} ms, {int(2 * 48 * DEPTH * 16)} tris each")

    for n in (1, 10, 50):
        centres = grid_points(n)
        side = 20.0 * (math.ceil(math.sqrt(n)) + 1)

        # a. Two shells: board bored at the major diameter (OCC, on a shape copy) + one ring per hole.
        doc = App.newDocument("H409_poly")
        body = make_board(doc, side, side)
        hole = tapped_holes(doc, body, centres, "ISO", "M6x1.0")
        board = hole.Shape.copy()
        t0 = time.perf_counter()
        bores = Part.makeCompound([Part.makeCylinder(r_maj, DEPTH + 1, V(c.x, c.y, BOARD_H - DEPTH)) for c in centres])
        bored = board.cut(bores)
        t_bore = ms(t0)
        t1 = time.perf_counter()
        bv, bt = bored.tessellate(0.1)
        board_tris = np.array([(p.x, p.y, p.z) for p in bv])[np.array(bt)]
        t_tess = ms(t1)
        t2 = time.perf_counter()
        rpts, rtris = threaded_ring(D, P, BOARD_H - DEPTH, BOARD_H, r_maj + 0.2)
        ring = rpts[rtris]                                            # (T, 3, 3), built once per thread size
        offs = np.array([(c.x, c.y, 0.0) for c in centres])
        rings = (ring[None, :, :, :] + offs[:, None, None, :]).reshape(-1, 3, 3)
        t_gen = ms(t2)
        t3 = time.perf_counter()
        path = os.path.join(tmp, f"twoshell_{n}.stl")
        write_stl(path, np.concatenate([board_tris, rings]))
        t_write = ms(t3)
        check = Mesh.Mesh(path)
        row("4c", f"{n} holes, two shells",
            f"bore {t_bore:.0f} + tessellate {t_tess:.0f} + rings {t_gen:.0f} + write {t_write:.0f} = "
            f"{t_bore + t_tess + t_gen + t_write:.0f} ms; {check.CountFacets} facets, ring watertight={watertight(rtris)} "
            f"vol {signed_volume(rpts, rtris):.1f}, {check.countComponents()} shells")

        # b. One shell: the real board mesh (tap-drill hole) minus threaded plugs, Mesh.difference.
        # It crashes freecadcmd 1.1.4 (exit 245, no traceback) on the first hole, so it runs only when asked.
        if not os.environ.get("H409_MESH_BOOLEAN"):
            if n == 1:
                row("4d", "one shell (Mesh.difference)", "skipped: crashes freecadcmd 1.1.4; H409_MESH_BOOLEAN=1 runs it")
            App.closeDocument(doc.Name)
            continue
        t0 = time.perf_counter()
        bm = Mesh.Mesh(board.tessellate(0.1))
        t_tess = ms(t0)
        ppts, ptris = threaded_plug(D, P, BOARD_H - DEPTH, BOARD_H + 0.5)
        t1 = time.perf_counter()
        plugs = Mesh.Mesh(sum((to_facets(ppts, ptris, (c.x, c.y, 0)) for c in centres), []))
        t_gen = ms(t1)
        t2 = time.perf_counter()
        try:
            cut = bm.difference(plugs)
            t_bool = ms(t2)
            ok = f"solid={cut.isSolid()}, nonmanifold={cut.hasNonManifolds()}, self-intersect={cut.hasSelfIntersections()}"
            vol_note = f"vol {cut.Volume:.0f}"
        except Exception as exc:          # Mesh booleans can fail; record it rather than stop the probe
            t_bool, ok, vol_note = ms(t2), f"failed: {exc}", ""
        row("4d", f"{n} holes, one shell (Mesh.difference)",
            f"tessellate {t_tess:.0f} + plugs {t_gen:.0f} + difference {t_bool:.0f} ms; {ok} {vol_note}")
        App.closeDocument(doc.Name)


def table():
    print("\n=== H409 benchmark table ===")
    w = max(len(label) for _, label, _ in ROWS)
    for sec, label, value in ROWS:
        print(f"{sec:<3} {label:<{w}}  {value}")


with tempfile.TemporaryDirectory() as tmp:
    print(f"FreeCAD {'.'.join(App.Version()[:3])}")
    section_sizes()
    section_counts()
    section_export_opt_in(tmp)
    section_polygon(tmp)
    table()
