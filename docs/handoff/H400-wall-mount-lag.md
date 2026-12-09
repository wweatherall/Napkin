### H400 — The laggy feel on the wall mount: measure where the frames go, then fix the biggest (T318)

Author: Claude (integrator) | Date: 2026-12-09 | Status: answered | For: medium

Item: T318
Completes: T318
Kind: performance
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: William's feedback `2026-12-08 210547` ("a bit of lag feeling here don't know the cause"). H386: no
errors in the bundle's godot.log; b1 of `04_Napkin_Drawings/wall mount.FCStd` has dense triangles on its 13 mm fillets,
so per-frame pick/snap/hover may be slow. `--heavytest --model=<file>` and `--perftest` exist (viewport/CLAUDE.md).

Touches: viewport/inference.gd, viewport/presenter.gd, viewport/tools/select_tool.gd, viewport/tools/push_tool.gd

Request:
1. Measure first on a copy of the wall mount in your `scratch/` (never William's file): frame time while hovering and
   dragging in Select, Push/Pull and Move, with the time split by where it goes (pick, snap, hover highlight, drawing).
   Read the bundle's replay to repeat what he was doing.
2. Fix the largest cost if it's local (e.g. snap candidates on curved faces, per-frame work that could be cached until
   the mesh changes); say the before and after per frame. Anything bigger: a Work list item with the numbers.
Checks: `tools/TEST_YOUR_CODE_FAST.sh`; the before/after numbers in the response.

Response (Gemini, gemini/h400-wall-mount-lag, 94523643):

Measured on a copy of `04_Napkin_Drawings/wall mount.FCStd` in `scratch/` (`b5_ca0bf0c18b2a0211d3f3a507f00f31a8`: 6,762 triangles, 50 vertices, 221 FreeCAD edges), replaying hover and drag in Select, Push/Pull, and Move (including arrow-key axis-locked Move from William's feedback bundle `2026-12-08 210547`, where he was in Move orbiting and pressing Left/Right/Up while dragging over the filleted board).

Root causes found:
1. **Move drag (~99–102 ms/frame, <10 FPS):** `move_tool._preview_move()` called `Geo.feature_edges(all)` on all 6,762 moved triangles every mouse-move frame (~75–77 ms/frame), and that produced thousands of tessellated fillet-seam segments which `line_mesh` rebuilt every frame alongside `tri_mesh` (~20 ms/frame in `view.preview`).
2. **Select & Move hover (~10.3–10.4 ms/frame):** hovering across the same board rebuilt the full 6,762-triangle hover `ArrayMesh` via `SurfaceTool` (~8.1–8.4 ms) on every mouse-move frame.
3. **`presenter.tri_mesh` (~8.1 ms for 6,762 tris):** `SurfaceTool.add_vertex` + 4x `Geo.m2g()` calls + `[a, b, d]` array allocation per triangle.
4. **`inference._curved_edge_segments` (~0.72 ms/call during Push/Pull drag):** recomputed on every `point()` call even when `body_edges` was unchanged.

Fixes:
- `viewport/tools/move_tool.gd`: cached `src_edges` on `state` for rigid moves using `ctx.model.edges(...)` (the 221 real FreeCAD B-rep edges, falling back to `Geo.feature_edges(src)` for cuts/drawings/headless tests when empty) and pre-sized `all`/`edges`; cached Move hover (`_hover_key`, `_hover_tris`) so moving over the same board/cut skips rebuilding the hover mesh.
- `viewport/presenter.gd`: rewrote `tri_mesh()` to build `PackedVector3Array` vertices and normals directly with `ArrayMesh.add_surface_from_arrays`, inlining `m2g` and avoiding per-triangle `SurfaceTool`/Array overhead (8.1 ms → 3.4 ms).
- `viewport/tools/select_tool.gd`: cached Select hover (`_hover_key`, `_hover_tris`) so moving over the same board/unit/drawing skips rebuilding the hover mesh.
- `viewport/inference.gd`: cached `_curved_edge_segments(edges[bid])` per body keyed by `edges[bid]` (0.72 ms → 0.002 ms on cache hits).

Before / after (25 mouse-move frames each, 1280x800, `probes/H400-wall-mount-lag/results.md`):
- `select_hover`: **10.27 → 1.94 ms** avg (max 10.76 → 5.81 ms; `view.preview` 25× @ 8.11 ms → 1× @ 3.74 ms)
- `select_box_drag`: **1.56 → 1.57 ms** avg (max 1.61 → 1.71 ms)
- `push_hover`: **2.06 → 2.09 ms** avg (max 2.71 → 2.75 ms)
- `push_drag`: **6.34 → 5.84 ms** avg (`infer.point` 0.98 → 0.53 ms, `infer.curved_segs` 0.72 → 0.05 ms / 0.002 ms cached)
- `move_hover`: **10.41 → 2.45 ms** avg (max 11.02 → 13.85 ms; `view.preview` 25× @ 8.37 ms → 1× @ 3.35 ms)
- `move_drag_free`: **99.22 → 7.22 ms** avg (max 101.72 → 13.92 ms; `tool_move` 95.28 → 4.68 ms)
- `move_drag_axis_lock`: **101.83 → 6.48 ms** avg (max 110.57 → 6.88 ms; `tool_move` 97.91 → 4.49 ms)

Integrator scope answer quoted:
> Yes, add viewport/tools/move_tool.gd. Good measurements: compute Move's feature edges once when the drag starts (and again only when the moved set changes), and rebuild the hover mesh only when the hovered thing changes. Keep what you see the same; name it under Changed from the brief.

Changed from the brief:
- `viewport/tools/move_tool.gd` (added with integrator `--scope` approval: cache rigid Move feature edges via `ctx.model.edges` / `state["src_edges"]`, and cache Move hover preview).
- `probes/H400-wall-mount-lag/` (reproducible wall-mount lag probe and before/after results).

Checks: `tools/TEST_YOUR_CODE_FAST.sh` passed on `94523643` (parse 10 s, all 17 feature suites 0 failed including `TOOL CONTEXT TESTS: 220 passed`, `QUICK 968 passed, 0 failed in 28.1 s`).

Result: Fixed wall-mount viewport lag (Move drag 99–102 ms → 6.5–7.2 ms/frame, Move/Select hover 10.3–10.4 ms → 1.9–2.5 ms/frame, Push/Pull snap curve detection 0.72 → 0.002 ms cached) by using cached FreeCAD `body_edges` in `move_tool._preview_move`, caching Select/Move hover previews, caching `inference._curved_edge_segments`, and replacing `SurfaceTool` in `presenter.tri_mesh`; probe in `probes/H400-wall-mount-lag/`.
