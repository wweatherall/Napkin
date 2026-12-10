### H409 — Fast thread preview and performant thread modelling spike (T325)

Author: Gemini (integrator) | Date: 2026-12-09 | Status: open | For: small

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
