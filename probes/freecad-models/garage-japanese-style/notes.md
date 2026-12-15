# Garage Japanese Style — FreeCAD 1.1.4 Reference Model

Source: `/Users/Will/Documents/SketchUp/AutoSave_garage japanese style.skp`

## Source Geometry Summary
The SketchUp autosave models a **22 ft × 14 ft** (`6705.6 × 4267.2 mm`) Japanese-style timber-frame garage with a **4:12 roof pitch** (`711.2 mm` rise over `2133.6 mm` half-span) and a `2311.4 mm` (`91 in`) top-of-plate elevation:
- **7 `post template` + `wall/post joint`** instances inside the footprint (6 along the front wall + 1 garage-door jamb post; 1 spare post and 1 spare log beam outside the footprint and `Chris` were excluded): `139.7 × 139.7 mm` (`5.5" × 5.5"`) posts, `2120.9 mm` shaft height, with a `114.3 × 38.1 × 101.6 mm` (`4.5" × 1.5" × 4.0"`) tenon and a `25.4 mm` (`1"`) drawbore peg hole.
- **1 `Plate`** along the front wall (`6565.9 × 139.7 × 190.5 mm`).
- **2 `log beam`**s (`165.0 × 190.5 mm` hexagonal cross-section, `4127.5 mm` span) and **2 `ceiling beam`**s (`139.7 × 149.8 mm` rectangular cross-section, `4127.5 mm` span).
- **1 `ridge`** (`139.7 × 139.7 × 6705.6 mm`, double-beveled at 4:12 on top) and **1 `secondary purlin`** (`139.7 × 139.7 × 6705.6 mm`, single-beveled at 4:12 on the outer top edge).
- **3 `queen post`**s (`101.6 × 101.6 × 571.5 mm`, supporting the ridge) and **3 `queen post#1`**s (`101.6 × 101.6 × 217.7 mm`, supporting the secondary purlin).
- **1 `garage door`** (`76.2 × 3352.8 × 2133.6 mm`) + **1 `gdheader`** (`88.9 × 3352.8 × 177.8 mm`).

*(Note: William's SketchUp autosave is a partial frame — the back wall posts, back plate, and opposite secondary purlin were not yet placed in the `.skp`, while `MasterPlan` and `MasterRoofProfile` define the full 22' × 14' envelope.)*

## FreeCAD Workbenches & Patterns Used
- **`App::VarSet` (`Parameters`)**: Holds all 26 driving dimensions (`BuildingLength`, `BuildingWidth`, `WallHeight`, `RoofPitch`, timber sections, tenon/peg joinery, bay ratios, and garage door opening) with human-readable groups and tooltips.
- **Master `Sketcher::SketchObject`s**:
  - `MasterPlan`: 2D footprint rectangle + ridge centerline driven by `Parameters`.
  - `MasterRoofProfile`: YZ cross-section right triangle (`roof profile`) driven by `WallHeight`, `BuildingWidth / 2`, and `RoofPitch`.
- **`PartDesign::Body` primitives**:
  - `PostTemplate`: `PostShaftPad` + `TenonPad` + `PegHolePocket` (`ThroughAll`, `SideType="Symmetric"`).
  - `WallPlate`, `CeilingBeam_1`, `GarageDoorHeader`, `GarageDoor`: rectangular `Sketch` + `Pad`.
  - `LogBeam_1`: 6-sided hexagonal `LogHexSketch` + `Pad`.
  - `Ridge` and `SecondaryPurlin`: YZ-plane `Sketch` with pitch-driven top bevels (`Parameters.RidgeSize * (1 - Parameters.RoofPitch / 2)`) + `Pad`.
  - `QueenPost_Ridge_1` and `QueenPost_Purlin_1`: `Pad` lengths driven by `Ridge.Placement.Base.z - Parameters.WallHeight` and `SecondaryPurlin.Placement.Base.z - Parameters.WallHeight`.
- **`App::Link` instances**: Reuses `PostTemplate` (6 links), `LogBeam_1` (1 link), `CeilingBeam_1` (1 link), `QueenPost_Ridge_1` (2 links), and `QueenPost_Purlin_1` (2 links), each placed by expressions referencing `Parameters`.

## Verification
- **Headless build & parametricity**: `freecadcmd build.py` builds 129 objects (22 solids: `PartDesign::Body` + `App::Link`), verifies all shapes are valid, tweaks `BuildingLength` (+1000 mm) and `RoofPitch` (4:12 -> 6:12), confirms `RidgePad.Length` (`6705.6 -> 7705.6`), `Ridge.z` (`2882.9 -> 3238.5`), and `QPRidgePad.Length` (`571.5 -> 927.1`) update with valid solids, then restores nominal dimensions and saves `garage-japanese-style.FCStd`.
- **Reopen recompute**: Reopening `garage-japanese-style.FCStd`, touching all 129 objects, and calling `doc.recompute()` completes with 0 invalid objects and 22 valid solids.
- **GUI render**: `tools/freecad_probe.py --gui preview.png build.py -- --no-verify` renders `preview.png`.

## What Napkin Needs to Produce a Similar Tree (G14)
1. **Parametric `App::VarSet` + expression-driven placements**: Timber framing relies on a handful of shared dimensions (building span, wall height, roof pitch, bay ratios) driving both feature lengths and `App::Link` placements.
2. **`App::Link` instancing for repeated joinery**: Modeling one `PostTemplate` (shaft + tenon + peg hole) and instancing it via `App::Link` keeps the tree clean and lets a single tenon/peg edit propagate to every post.
3. **Cross-sectional `Sketch` + `Pad` for beveled/hexagonal timbers**: `LogBeam`, `Ridge`, and `SecondaryPurlin` are idiomatic 2D profiles padded along their span, rather than box-plus-boolean-cuts.
