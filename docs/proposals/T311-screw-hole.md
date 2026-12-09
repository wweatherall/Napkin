# T311 — Screw hole tool: pilot study of FreeCAD's `PartDesign::Hole` (H399)

William, 2026-12-08: *"a Screw hole tool that brings in FreeCAD's whole PartDesign Hole (countersink, counterbore, threads and the rest)."*
William, 2026-12-09: *"a coder can do a pilot study and come back with some ideas of how to implement in a way that fits with existing implementations of features."*

Probe: [probes/H399-hole.py](../../probes/H399-hole.py) (FreeCAD 1.1.4, run with `python3 tools/freecad_probe.py probes/H399-hole.py`). Nothing built.

---

## 1. What FreeCAD's `PartDesign::Hole` does

| Aspect | Observed behaviour in FreeCAD 1.1.4 | Fit with Napkin |
|---|---|---|
| **Profile** | Takes a placed `Sketcher::SketchObject` (`MapMode = Deactivated`) with one or more `Part.Circle`s **or** non-construction `Part.Point`s (`construction=True` fails with `Linked shape object is empty`). **Ignores circle radius** — hole diameter comes solely from `Diameter` or `ThreadType`/`ThreadSize`. | Matches Napkin's `MapMode = Deactivated` placed sketches. Using `Part.Point` avoids a misleading circle radius. |
| **Direction** | Drills along `-sketch_normal` into the solid (`Reversed = False`). Works on top faces, bottom faces (`normal = (0,0,-1)`), and slanted faces (tested at 30°). | Matches `Pocket` and Napkin's face/slant planes (`TiltPlane`). |
| **Depth** | `DepthType`: `Dimension` (`Depth`, with `DrillPoint = Angled` 118° or `Flat`, `DrillForDepth`) or `ThroughAll`. | `ThroughAll` adapts automatically when `Pad.Length` changes (20 → 30 mm). |
| **Head cuts (`HoleCutType`)** | `None`, `Counterbore`, `Countersink` (`HoleCutCountersinkAngle`, default 90°), `Counterdrill`, plus fastener-head standards per thread type (e.g. `ISO 10642`, `ISO 4762`, `DIN 7984`, `ISO 7046`, etc.). Auto-populates `HoleCutDiameter` and `HoleCutDepth`; `HoleCutCustomValues = True` overrides them. | Covers countersink, counterbore, and standard socket/flat-head screws natively. |
| **Standards & threads** | 11 `ThreadType`s: `None`, `ISOMetricProfile` (40 sizes, e.g. `M6x1.0`), `ISOMetricFineProfile` (171), `UNC` (33), `UNF` (25), `UNEF` (24), `NPT` (19), `BSP` (24), `BSW` (30), `BSF` (30), `ISOTyre` (19). `Threaded = False` sets clearance diameter by `ThreadFit` (`Fine`/`Medium`/`Coarse`: M6 → 6.4/6.6/7.0 mm); `Threaded = True` sets tap-drill diameter (M6 → 5.0 mm) with `ThreadDepthType` (`Hole Depth`, `Dimension`, `Tapped (DIN76)`). | Machine/pipe standards are built in. Wood screws (e.g. #8, #10) are not in FreeCAD's table, so Napkin can either use `ThreadType = None` with custom dimensions or map wood-screw presets onto `Diameter` + `Countersink`. |
| **Cosmetic vs modelled threads** | `ModelThread = False`: **3.6 ms**, 9 faces, 12 verts. `ModelThread = True` (3D helical thread): **616.5 ms** (M6x1.0) to **1636.6 ms** (M1.2), 48–132 faces, 55–139 verts. | Default must be `ModelThread = False` (G01: Feel first). Modelled threads are ~170–450× slower and inflate meshes. |
| **Save & Napkin ops** | All properties (`ThreadType`, `ThreadSize`, `HoleCutType`, `DepthType`, etc.) survive `.FCStd` save/reopen identically. Moving `sk.Placement` moves the hole; `Body` moves, `App::Link`, `PartDesign::LinearPattern` on the Hole, `PartDesign::Mirrored`, `Part::Mirroring`, and `PartDesign::Fillet` on board edges all recompute cleanly (`valid=True`). | Plays cleanly with Napkin's `edit_frame` (Links/mirrors), native rows (`LinearPattern`), and downstream fillets. |

---

## 2. Three ways it could fit Napkin

### Option A: Circle variant ("Screw hole" under Circle's toolbar arrow)

- **Gesture**: Pick Circle → "Screw hole" variant (`C, C`). A top-right strip (like Fillet's Profile strip) holds the hole spec (Cut: Plain / Countersink / Counterbore; Standard/Size or custom Diameter; Through / Blind depth; Clearance / Tapped). Click a face to place the hole centre (snapping to vertices, midpoints, guides, axis locks); either commit at once with the strip's depth or drag/type depth on a second click.
- **Op**: `hole` op in `worker/hole.py` creating a placed `Part.Point` sketch + `PartDesign::Hole` in the target `Body` (routed through `edit_frame` for Links/mirrors).
- **Draft**: Live violet cut cylinder + countersink cone / counterbore step on hover and during placement.
- **What's typed**: `6` (diameter), `6,15` (diameter, depth), or a standard like `M6` / `through`.
- **Cost**: **Medium (M)** — extends `circle_tool.gd` with `VARIANTS` and a top-right strip; adds `worker/hole.py` and draft geometry.
- **Trade-off**: Circle is a 2D drawing tool (creates a sketch without cutting). Making a Circle variant cut 3D material directly blurs the boundary between 2D drawing tools and 3D Push/Pull.

### Option B: Push/Pull variant (on an existing Circle)

- **Gesture**: Draw a Circle, then pick Push/Pull → "Screw hole" variant (or toggle via `⌥`). Click the circle, drag into the board to set depth (or `through`), while a top-right strip or `Tab` picks Plain / Countersink / Counterbore and standard/thread options.
- **Op**: `hole` op targeting `target.rect` (the Circle sketch) and attaching `PartDesign::Hole` to it.
- **Draft**: Violet cut cylinder with countersink/counterbore preview as you push into the board.
- **What's typed**: Depth (`12`, `-12`, `through`), matching Push/Pull.
- **Cost**: **Medium-High (M–L)** — Push/Pull already has 5 variants (`join`, `separate`, `connect`, `sweep`, `to_point`), and `PartDesign::Hole` ignores the circle's radius whenever a standard `ThreadType` is active (surprising if a 10 mm circle turns into a 6.6 mm M6 hole). Also requires two tools (Circle, then Push/Pull) for every hole.

### Option C: A tool of its own — Hole (`H`) *(Recommended)*

- **Gesture**: One-step placement, like placing hardware. Pick **Hole (`H`)**; a compact top-right strip (same pattern as Fillet's `profile_library` strip in `fillet_tool.gd`) shows:
  - **Cut**: `Plain` | `Countersink` | `Counterbore` (plus optional standard head presets)
  - **Size**: custom diameter or `ISO Metric` / `UNC` (and optional wood-screw) preset
  - **Depth**: `Through` or `Blind` (mm)
  - **Thread**: `Clearance` | `Tapped` (cosmetic `ModelThread = False` by default)
  Hovering any board face shows a live violet ghost of the hole (snapped to vertices, midpoints, guides, and `TiltPlane` if slanted). **Click places the hole** immediately when `Through` or preset `Blind` is set (or click-then-drag/type depth if desired).
- **Op**: `hole` op in `worker/hole.py` (`plane`, `center`, `diameter`, `depth_type`, `depth`, `cut_type`, `cut_diameter`, `cut_depth`, `cut_angle`, `thread_type`, `thread_size`, `threaded`, `thread_fit`, `drill_point`, `model_thread=False`). Creates a placed `Part.Point` sketch + `PartDesign::Hole` in the `Body` (via `edit_frame` for Links/mirrors).
- **Draft**: Live violet cut preview (cylinder + countersink cone or counterbore step) on hover and on commit before FreeCAD's wave returns.
- **What's typed**: `6` (diameter), `6,15` (diameter, depth), or `M6` / `M6,15` / `through` + Enter.
- **Cost**: **Medium (M)** — one new tool (`viewport/tools/hole_tool.gd`), one new worker module (`worker/hole.py`), one icon, and a compact top-right strip. Keeps Circle purely 2D and Push/Pull's menu clean.

---

## 3. Recommendation

**Option C (a dedicated Hole tool, key `H`)**:
1. **Cleanest mental model**: Placing a screw hole is one action (pick spec, click location), not draw-a-circle-then-push-it.
2. **No radius surprise**: Using a `Part.Point` sketch as `Profile` matches how `PartDesign::Hole` actually works (it ignores circle radius).
3. **Fits existing patterns**: Reuses `TiltPlane`, `edit_frame`, and the top-right strip pattern from `fillet_tool.gd`.
4. **Fast by default**: `ModelThread = False` keeps recompute at ~4 ms; full `PartDesign::Hole` properties are saved in `.FCStd` and editable later.

---

## 4. Questions for William

1. **Where it lives**: Dedicated **Hole (`H`)** tool (recommended), or a Circle / Push-Pull variant?
2. **Placement gesture**: Click-to-place using the strip's depth/through setting (fastest for laying out multiple screws), or click centre then drag/type depth on every hole?
3. **Wood screws**: Start with `Plain` / `Countersink` / `Counterbore` + custom diameter + FreeCAD's built-in `ISO Metric` / `UNC` standards, or also add a small woodworking preset list (#6, #8, #10, #12 wood screws with 82°/90° countersink)?
4. **Modelled threads**: Keep `ModelThread = False` (cosmetic, ~4 ms) by default with an opt-in toggle in Object Properties (noting ~0.6–1.6 s per hole when enabled)?
