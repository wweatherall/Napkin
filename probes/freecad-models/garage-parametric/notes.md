# Parametric Garage — FreeCAD 1.1.4 Reference Model

Source: `/Users/Will/Downloads/3D Printing/garagepara.blend` (and `/Users/Will/Downloads/3D Printing/garage.blend`)

## 1. Source Inspection & Scale

Both `.blend` files have `bpy.context.scene.unit_settings.scale_length = 0.001` (`MILLIMETERS`), where `1 BU` corresponds to `10 mm` (1 cm) in real-world building scale:
- **Footprint**: `4200 × 5400 mm` (`420 × 540 BU`, ~14 × 18 ft), posts `150 × 150 × 2000 mm` at `1750 mm` bay spacing, wall plates `150 × 200 mm` (`Z = 2000..2200 mm`).
- **Roof & Timber Frame**: Peak at `2926.5 mm`, ~19.1° (near 4:12) pitch, `300 mm` gable overhangs (`Y = -300..5700 mm`), `420 mm` eave overhangs (`X = -420..4620 mm`), 4 arched log tie beams (`Circle`..`Circle.003`), purlins at `X = 3100 mm` (and mirrored `1100 mm`) on queen posts, and ridge beam on center queen posts.
- **Enclosure & Openings**: `200 mm` exterior walls on a concrete slab (`SlabMargin = 740 mm`), with boolean cutouts for the front garage door (`2740 × 2118 mm`), left side door (`962 × 1581 mm`), left side window (`1440 × 894 mm`), and rear gable window (`930 × 930 mm`).
- **4 Parametric Empties in `garagepara.blend`**:
  - `Empty Building Width` (`X = 420.0 BU` -> `BuildingWidth = 4200 mm`)
  - `EmptyPeak` (`Z = 292.65 BU` -> `PeakHeight = 2926.5 mm`)
  - `EmptyPurlin` (`X = 310.0 BU` -> `PurlinPos = 3100 mm`)
  - `Empty Overhang Upper Part` (`Y = -32.3 BU` -> `Overhang = 300 mm`)

## 2. FreeCAD Architecture & Workbenches Used

- **`App::VarSet` (`Parameters`)**: Exposes the 4 primary drivers (`BuildingWidth`, `PeakHeight`, `PurlinPos`, `Overhang`), building/timber/opening dimensions, and derived expressions (`PlateTopZ`, `HalfWidth`, `RoofSlope`, `RoofPitchDeg`, `EaveZ`, `PurlinRoofZ`).
- **`Sketcher` Master Skeletons**: `MasterPlan` (XY) and `MasterCrossSection` (XZ) capture the footprint, overhang envelope, centerline, and roof slope in two readable reference sketches.
- **`PartDesign::Body` (`Pad`, `Pocket`, `AdditivePipe`)**:
  - Posts, wall plates, purlins, ridge beam, queen posts, slab, sloped roof sheathing/outer layers, and fascia boards are clean `Sketcher` + `Pad` bodies.
  - `TieBeam` sweeps a circular profile (`TieBeamProfile`, `NormalToEdge`) along a 3-point `Part.ArcOfCircle` (`TieBeamPath`) using `PartDesign::AdditivePipe` (`Frenet`).
  - Wall openings (garage door, side door & side window, rear window) are `PartDesign::Pocket` (`Type=1` ThroughAll, `SideType="Symmetric"`) directly inside `FrontGableWall`, `SideWall_L`, and `BackGableWall`, avoiding floating boolean cutter boxes.
- **`Draft.make_ortho_array` (`use_link=True`)**: Arrays `Post_L`, `TieBeam`, `RidgeQueenPost`, and `PurlinQueenPost_R` 4× along `Y` with `IntervalY.y = Parameters.BaySpacing`.
- **`Part::Mirroring`**: Mirrors left/right posts, wall plates, purlins, purlin queen posts, roof layers, and eave/gable fascia across `Base.x = Parameters.HalfWidth` (and `Base.y = Parameters.BuildingLength / 2` for rear gable fascia).
- **`App::Part` Sub-assemblies**: Organizes the 227-object tree into `TimberFrame`, `Roof`, and `Enclosure`.

## 3. Replacing Blender Hooks with FreeCAD Expressions

In `garagepara.blend`, 19 `HOOK` modifiers bind mesh vertex subsets to the 4 empties. In FreeCAD, the same parametric intent is expressed without mesh-vertex indices:
- Changing `Parameters.BuildingWidth` updates `HalfWidth`, `RoofSlope`, `EaveZ`, `PurlinRoofZ`, all mirror planes (`Base.x`), the `TieBeam` arch span, roof widths, and gable wall widths.
- Changing `Parameters.PeakHeight` updates `RoofSlope`, `PurlinRoofZ`, ridge beam/queen-post heights, roof sheathing/outer slopes, rake fascia, and gable wall peaks.
- Changing `Parameters.PurlinPos` moves `Purlin_R` and `PurlinQueenPosts_R` (and their `Part::Mirroring` counterparts) while automatically tracking the roof slope via `PurlinRoofZ`.
- Changing `Parameters.Overhang` extends all longitudinal beams (`WallPlate_*`, `Purlin_*`, `RidgeBeam`), roof layers, and fascia boards.

## 4. Verification

- **Nominal build**: `227` objects, all solids `isValid() == True`, `doc.recompute()` clean.
- **Parametric sweep**: Independently varied `BuildingWidth=5200 mm`, `PeakHeight=3400 mm`, `PurlinPos=3500 mm`, and `Overhang=500 mm`; all 75 dependent objects recomputed with zero errors and all solids valid.
- **Reopen check**: Reopening `garage-parametric.FCStd` in `freecadcmd` and running `doc.recompute()` succeeds with zero errors.

## 5. Implications for Napkin (G14)

To produce a human-readable FreeCAD tree like this from Napkin:
1. **Named parameter store (`App::VarSet`)**: Expose key user-named dimensions and derived expressions so edits don't require hunting through individual feature lengths.
2. **In-body `Pocket` for openings**: Cutting doors and windows as `PartDesign::Pocket` features inside the wall `Body` keeps the tree clean instead of leaving separate cutter solids at the root.
3. **Link arrays + symmetry mirrors**: Using `Draft` link arrays (`use_link=True`) for repeated bays and `Part::Mirroring` anchored to `HalfWidth` keeps repeated structural members synchronized.
4. **Expression-driven `AdditivePipe`**: Sweeping a profile along a 3-point arc sketch supports curved/arched timber braces natively.
