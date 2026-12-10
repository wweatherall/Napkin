# T325: fast thread preview and fast printable threads (H409)

William, 2026-12-09: *"see how performant we can get thread modeling. Or at least a thread preview. … we have less
constraints than FreeCAD does, so we can probably spend some compute making threading fast because our model is
polygons rather than like an algebraic perfection."*

Probes: [probes/H409-thread-preview.py](../../probes/H409-thread-preview.py) (FreeCAD 1.1.4 and numpy:
`python3 tools/freecad_probe.py probes/H409-thread-preview.py`) and
[probes/H409-thread-preview/](../../probes/H409-thread-preview/) (Godot 4.6.1, Compatibility renderer: the shader,
the mesh builder, shots). Measured on this Mac, 2026-12-10. Nothing in Napkin changed. Napkin has no Hole tool yet
(T311 recommends one) and no STL export (only GLB and STEP, `worker/export.py`), so both are assumed below.

Every hole is a tapped M6x1.0, 12 mm deep, in a 20 mm board, unless a row says otherwise.

---

## 1. What FreeCAD's modelled threads cost

| Case | `ModelThread = False` | `ModelThread = True` |
|---|---|---|
| M3x0.5, one hole | 3.5 ms, 516 tris | 1656 ms, 26 246 tris |
| M6x1.0, one hole | 3.4 ms, 516 tris | 863 ms, 13 360 tris |
| M10x1.5, one hole | 3.7 ms, 516 tris | 620 ms, 9 862 tris |
| UNC 1/4-20, one hole | 3.6 ms, 516 tris | 707 ms, 11 322 tris |
| 10 M6 holes (one Hole, 10 points) | 15.8 ms | 3 319 ms (332 ms/hole) |
| 50 M6 holes | 60 ms | 23 617 ms (472 ms/hole), 667 412 tris |

Tris are `Shape.tessellate(0.1)`, as Napkin's mesh files. A finer pitch costs more (M3 is twice M6). Many holes in
one `Hole` share some work (10 holes: 332 ms each), but 50 still take 24 s. Every recompute of anything after the
Hole in that Body pays it again, so modelled threads in the live document are out (G01), as H399 said.

## 2. Viewport preview: shader vs polygon mesh (Godot)

| | (a) Shader on the plain bore | (b) Helical polygon mesh |
|---|---|---|
| What it is | `thread.gdshader` on the tap-drill bore FreeCAD already gives (`ModelThread = False`): each pixel finds its place on the helix, tilts its normal to the flank, darkens the root | The threaded surface itself, 48 around x 16 rows per pitch, analytic normals, replacing the bore's faces |
| Extra triangles per hole | 0 (the bore stays 96) | 18 432 |
| Build, 1 / 20 / 100 holes | nothing to build | GDScript: 4.3 / 84 / 455 ms (SurfaceTool + generate_normals: 17 / 355 / 1886 ms); numpy: 0.8 / 9 / 47 ms |
| Frame, 100 holes, 900x560 | 2.00 ms (plain bores: 2.06 ms) | 3.25 ms |
| Close-up | Convincing grooves; the rim and silhouette stay a smooth circle, no thread start at the top | Real ridges, a real thread start at the rim, correct silhouette |
| Normal zoom | Reads as a threaded hole (dark rings) | Reads as a plain hole: ridges are lighter and sub-pixel |
| Pitch accuracy | Exact (computed per pixel from pitch and diameter); ISO and UNC share the 60° profile | Exact at the rows; 16 rows per pitch |

Shots: [closeup_shader.png](../../probes/H409-thread-preview/closeup_shader.png),
[closeup_mesh.png](../../probes/H409-thread-preview/closeup_mesh.png),
[normal_zoom.png](../../probes/H409-thread-preview/normal_zoom.png) (shader left, mesh right).
Godot's GPU timer reads 0 in the Compatibility renderer, so frame times are wall-clock with vsync off.
Holes of one size can share one mesh, so (b)'s build is per size, not per hole; 100 different sizes is the worst case.

## 3. Printable threads at export

| Way | 1 hole | 10 holes | 50 holes | Result |
|---|---|---|---|---|
| E1: `ModelThread = True` only while exporting, then back | 954 ms (flip on 893 + STEP 15 + STL 40 + flip back 5) | 3 813 ms | 26 642 ms | Exact B-rep threads; STEP gets real threads. The 50-hole mesh was **not closed** (`Mesh.isSolid() = False`) |
| E2: polygon threads, two shells: board bored to the major diameter on a shape copy (OCC), plus one watertight threaded ring per hole, numpy straight to binary STL | 19 ms | 141 ms | 746 ms | Rings watertight and consistently oriented; overlapping the board by 0.2 mm, left for the slicer to union |
| E3: one shell: board mesh minus a threaded plug (`Mesh.difference`) | crashes `freecadcmd` 1.1.4 (exit 245, no traceback) | | | Skipped by default; `H409_MESH_BOOLEAN=1` runs it |

The polygon thread is the same function in Python, GLSL and GDScript: radius = ISO 68-1 basic profile of
(z − pitch · turn), cut flat at the tap drill. Its accuracy, as the threaded void's volume against the exact one:
32 x 8 per pitch −0.68 %, 48 x 16 −0.29 %, 96 x 32 −0.07 %. A 3D printer's nozzle is coarser than any of these.
E2's sizes: 37 k triangles a hole (its outer wall needn't be so fine: half that is easy); 50 holes is 1.9 M
triangles, a 94 MB STL.

E2 is 27–50x faster than E1. Most of what's left is FreeCAD's own: boring the copy and tessellating the board.

## 4. Recommendation

1. **The `.FCStd` keeps `ModelThread = False`** (G01, G02, G14): the file says "tapped M6" in FreeCAD's own words,
   and anyone can turn on modelled threads there.
2. **Preview: the shader (a)** (S, after the Hole tool): zero triangles, no build, no measurable frame cost, and it
   reads as threads at normal zoom, where the mesh doesn't. The worker sends each tapped hole's axis, top, depth,
   drill and major diameter and pitch in bodies.json (a protocol bump); the viewport draws a shaded cylinder just inside
   the bore. The draft can show it the moment the hole is placed, before FreeCAD answers.
   Later, if close-ups need the real silhouette, swap in the mesh (b) for holes near the camera only (M).
3. **STL export: polygon threads (E2)** (M, with a new STL export): a "Printable threads" choice on export,
   under a second for 50 holes, against 27 s.
4. **STEP export: E1** (S): exact threads only on request, with progress shown, because STEP readers expect exact
   geometry and the wait is per export, not per edit.

## 5. Questions for William

1. Is the shader enough for the preview, or do close-ups need the real ridges (mesh near the camera)?
2. STL with two overlapping shells per hole: the common slicers (PrusaSlicer, Orca, Bambu, Cura) union overlapping
   shells in one object, but this wasn't printed. Try one print, or insist on one shell (that needs a mesh boolean
   library such as manifold3d, a new dependency, since FreeCAD's `Mesh.difference` crashes)?
3. Printed threads usually want a clearance (about 0.1–0.2 mm on the flanks). A tunable, or leave it to the slicer?
4. Should exact threads in STEP be on by default for tapped holes, accepting about a second per hole at export?
