# Coffee Desk with Lee Valley Legs — FreeCAD 1.1.4 Reference Model

- **Source:** `/Users/Will/Documents/Blender/coffee desk lee valley legs.blend` (`Plane.001` tabletop + `Cylinder` Lee Valley hairpin leg with local X-mirror, boolean top trim, and 2-axis mirror across `Plane.001`). Decorative coffee beans, epoxy Geometry Nodes planes (`Plane.002`–`Plane.004`), and room walls (`Plane`, `Cube.005`, `Cube.006`) were omitted.
- **Files:**
  - `build.py` — reproducible FreeCAD 1.1.4 build script
  - `coffee-desk.FCStd` — generated parametric FreeCAD document
  - `preview.png` — isometric GUI render

## Workbenches & Patterns Used

1. **`App::VarSet` (`Parameters`)**
   Single source of truth for all dimensions, grouped under `Tabletop` (`DeskLength = 2000 mm`, `DeskWidth = 600 mm`, `TopThickness = 50 mm`, `TopBevel = 5 mm`) and `Legs` (`LegHeight = 868.7 mm`, `LegInsetX = 185.5 mm`, `LegInsetY = 129.0 mm`, `LegSplayX = 116.2 mm`, `LegSplayY = 203.2 mm`, `LegRodDiameter = 15.0 mm`, `LegTopSpread = 121.0 mm`, `LegFootRadius = 22.0 mm`, `LegYawAngle = -41.9 deg`).
2. **Master Skeleton (`MasterSkeleton`, `Sketcher::SketchObject`)**
   An `XY_Plane` reference sketch at `Z = 0` showing the centered tabletop footprint and the `-X, -Y` leg attachment-to-foot splay vector, driven by `Parameters.*` expressions.
3. **Tabletop (`Tabletop`, `PartDesign::Body`)**
   - `TabletopSketch` on `XY_Plane` with `AttachmentOffset.Base.z = Parameters.LegHeight`, symmetric centered rectangle driven by `DeskLength` and `DeskWidth`.
   - `TabletopPad` (`PartDesign::Pad`, `Length = Parameters.TopThickness`).
   - `TabletopBevel` (`PartDesign::Chamfer`, `UseAllEdges = True`, `Size = Parameters.TopBevel`) — uses `UseAllEdges = True` with an empty edge list so parametric dimension edits never hit topological naming errors on `Edge1..Edge12`.
4. **Master Hairpin Leg (`Leg_FL`, `PartDesign::Body`)**
   - Positioned at the `-X, -Y` foot center on the floor (`Z = 0`), with `Placement.Rotation.Yaw = atan2(LegSplayY, LegSplayX)` and `Pitch = atan2(hypot(LegSplayX, LegSplayY), LegHeight)` so local `+Z` points directly along the splay axis to the tabletop underside and local `Y` is the rod spread direction.
   - `LegPathSketch` on `YZ_Plane` defines the U-shaped hairpin centerline (bottom tangent `ArcOfCircle` of radius `LegFootRadius` + two straight rods extending 25 mm past `LegHeight` for clean trimming).
   - `LegProfileSketch` attached `NormalToEdge` on `LegPathSketch.Edge2` with diameter `LegRodDiameter`.
   - `LegSweep` (`PartDesign::AdditivePipe`, `Transition = "Round corner"`) sweeps the rod along all 3 spine edges.
   - `LegTopTrimSketch` + `LegTopTrim` (`PartDesign::Pocket`, `ThroughAll`, `Reversed = True`) oriented horizontally at world `Z = LegHeight` (`AttachmentOffset.Rotation.Pitch = -atan2(...)`), trimming the top rod ends flush against the tabletop underside just like Blender's `BOOLEAN(DIFFERENCE, Plane.001)`.
5. **Corner Mirrors (`Part::Mirroring`)**
   - `Leg_FR` mirrors `Leg_FL` across `YZ` (`Normal = (1, 0, 0)`), `Leg_RL` mirrors `Leg_FL` across `XZ` (`Normal = (0, 1, 0)`), and `Leg_RR` mirrors `Leg_FR` across `XZ`. Every leg stays parametrically linked to `Leg_FL` and `Parameters`.

## Verification

- `doc.recompute()` completes with zero errors; all 5 solids (`Tabletop`, `Leg_FL`, `Leg_FR`, `Leg_RL`, `Leg_RR`) pass `Shape.isValid()` and `len(Shape.Solids) == 1`.
- Parametricity check in `build.py` temporarily sets `Parameters.DeskLength += 400 mm`, recomputes, verifies `Tabletop` X-length grows by `400 mm` and `Leg_FL` X-min shifts by `-200 mm`, then restores `2000 mm` before saving.

## What Napkin Would Need to Produce a Similar Tree (G14)

- **`App::VarSet` (or named parameters)** exposed cleanly so dimensions like `DeskLength`, `LegInset`, and `LegSplay` can drive multiple bodies without hardcoding numbers.
- **2D Profile Sweep / Pipe (`PartDesign::AdditivePipe`)** along a sketch path (lines + tangent arcs) for bent metal hardware like hairpin legs, tubular frames, and wire pulls.
- **All-edge Chamfer (`UseAllEdges = True`)** for uniform edge bevels without topological edge-name fragility.
- **Multi-axis Mirror (`Part::Mirroring` / symmetric body mirror)** across world/parent planes so corner hardware stays linked to one master `PartDesign::Body`.
- **Expression-driven `Placement` / `AttachmentOffset`** for tilted/splayed parts trimmed flush against a horizontal mating plane.
