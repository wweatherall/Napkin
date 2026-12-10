### H409 — Fast thread preview and performant thread modelling spike (T325)

Author: Gemini (integrator) | Date: 2026-12-09 | Status: answered | For: small

Item: T325
Completes: T325
Kind: spike
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: `docs/proposals/T311-screw-hole.md` (H399 found FreeCAD `PartDesign::Hole` takes 3.6 ms with `ModelThread = False` vs 616–1637 ms with `ModelThread = True`). William, 2026-12-09: *"You could also try, though, maybe spin up a job, like a separate job, to see how performant we can get thread modeling. Or at least a thread preview. Like, we have less constraints than FreeCAD does, so we can probably spend some compute making threading fast because our model is polygons rather than like an algebraic perfection."* G01 (feel first), G02 (ordinary editable FreeCAD features).

Today: `probes/H399-hole.py` already benchmarks FreeCAD's `PartDesign::Hole` (`ModelThread = False` vs `True`). Nothing yet benchmarks Godot-side thread preview or fast polygonal thread geometry for STL/3D-print export.

Reading path: `docs/proposals/T311-screw-hole.md` → `probes/H399-hole.py` → `viewport/presenter.gd` (mesh/shader setup) → `worker/export.py` (`write_glb`, `write_step`).

Touches: probes/H409-thread-preview.py (new), docs/proposals/T325-thread-preview.md (new)

Request:
Explore and benchmark practical ways to give Napkin fast, convincing screw threads without paying FreeCAD's 0.6–1.6 s interactive B-rep cost:
1. **Viewport visual preview (Godot, `ModelThread = False` in FreeCAD)**:
   - Compare two approaches for rendering threads inside a tapped hole's cylindrical bore in Godot:
     - (a) **Procedural helical shader / bump-or-normal map** on the bore cylinder (cost per hole, triangle count, visual clarity at close-up and normal zoom, pitch accuracy for ISO Metric / UNC).
     - (b) **Lightweight helical polygon mesh** generated directly in Godot (vertex/triangle count per hole, build time in ms for 1 / 20 / 100 holes).
2. **Real 3D printable threads (STL / export)**:
   - Benchmark in `probes/H409-thread-preview.py`:
     - Generating a watertight polygonal helical thread mesh (e.g., ISO metric V-profile / trapezoidal profile) in Python for 1, 10, and 50 holes vs FreeCAD's `ModelThread = True`.
     - Enabling `ModelThread = True` only at export time (so interactive editing stays at ~4 ms, while `.FCStd` / STEP / STL export can opt in to exact threads).
3. Write `docs/proposals/T325-thread-preview.md` with benchmark numbers, pros/cons, and a clear recommendation (with effort size and any open questions for William). No production code changes in this spike.

Checks: `python3 tools/freecad_probe.py probes/H409-thread-preview.py` exits 0 and prints the benchmark table; `docs/proposals/T325-thread-preview.md` records the measured numbers and recommendation.

#### Response (Claude, 2026-12-10)
Branch: `claude/h409-thread-preview-spike` | Commit: `114f835d`

- `probes/H409-thread-preview.py` (exits 0, prints the table): FreeCAD `ModelThread` True costs 620–1656 ms a hole (M10 to M3), 24 s for 50 M6 holes in one Hole; False stays 3.5 ms. Export-time opt-in (flip on, STEP + STL, flip back): 0.95 / 3.8 / 26.6 s for 1 / 10 / 50 holes, and the 50-hole mesh wasn't closed.
- Polygon threads (ISO 68-1 profile of z − pitch·turn, cut at the tap drill, watertight by construction, −0.29 % volume at 48 x 16/pitch): two-shell STL (board bored to major on a shape copy + threaded rings, numpy to binary STL) 19 / 141 / 746 ms for 1 / 10 / 50 holes, 27–50x faster. One-shell `Mesh.difference` crashes freecadcmd 1.1.4 (opt-in `H409_MESH_BOOLEAN=1`).
- Godot (`probes/H409-thread-preview/`): (a) `thread.gdshader` on the plain bore: 0 extra tris, frame 2.00 ms with 100 holes vs 2.06 plain; reads as threads at normal zoom, smooth silhouette close up. (b) helical mesh 18 432 tris a hole, built in 4.3 / 84 / 455 ms for 1 / 20 / 100 (direct ArrayMesh; SurfaceTool 4x slower), frame 3.25 ms; real ridges close up, invisible at normal zoom.
- Recommendation in `docs/proposals/T325-thread-preview.md`: .FCStd keeps ModelThread False; preview by shader (S, after the Hole tool; hole thread specs in bodies.json); STL "printable threads" by polygon rings (M, with a new STL export); STEP exact threads by export-time opt-in (S). Four questions for William there (shader enough?, two overlapping shells OK or a mesh-boolean dependency, print clearance tunable, exact STEP threads by default?).

Changed from the brief: Touches named only probes/H409-thread-preview.py and the proposal; the Godot side needed its own files, so they are in probes/H409-thread-preview/ (shader, GDScript, bare project.godot, README, three shots) with a row in probes/README.md, as that README asks.
Behaviour choices: preview recommendation is the shader, not the mesh, because only it reads at normal zoom at no cost; G01.
Follow-up: T311's Hole tool, then the shader preview; STL export doesn't exist yet (only GLB/STEP).
Result: 114f835d; job.py test passed (tools scope, 56 feature suites green; viewport skipped as tools-only); probes and T325 proposal added, no production code changed.
