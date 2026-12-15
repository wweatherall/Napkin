# Door Plans (5-Panel Rail-and-Stile Door) — FreeCAD 1.1.4 Reference Model

## Source Reference
Inspected `/Users/Will/Documents/SketchUp/Door Plans.skp` using `probes/freecad-models/dump_source.py` (ignoring `Chris` and `background`):

- **Overall door**: `762.0 × 46.3 × 1981.2 mm` (30" × ~1-13/16" × 78")
- **Stiles (`stile` ×2)**: `133.3 × 46.3 × 1981.2 mm` (`5.25"` wide)
- **Bottom rail (`top rail#1` ×1)**: `495.3 × 46.3 × 184.1 mm` (`19.5" × 7.25"`)
- **Upper/mid rails (`top rail` ×5)**: `495.3 × 46.3 × 133.3 mm` (`19.5" × 5.25"`), pitched at `359.41 mm` (`PanelHeight + RailHeight`)
- **Panels (`panel` ×5)**: `495.3 × 19.0 × 226.1 mm` (`19.5" × 0.75" × 8.90"`), recessed `9.5 mm` behind the front face (`Y = 17.75 .. 36.80 mm`)
- **Beveled `45` moldings (`45` ×5)**: `495.3 × 9.5 × 226.1 mm` (`Y = 36.80 .. 46.30 mm`, flush with the front face)

## FreeCAD Workbenches & Patterns Used
- **`App::VarSet` (`Parameters`)**: Holds all driving dimensions (`DoorWidth`, `DoorHeight`, `DoorThickness`, `StileWidth`, `BottomRailHeight`, `RailHeight`, `PanelCount`, `PanelThickness`, `MoldingThickness`, `MoldingWidth`, `MoldingChamfer`) plus derived expressions:
  - `OpeningWidth = DoorWidth - 2 * StileWidth`
  - `PanelHeight = (DoorHeight - BottomRailHeight - PanelCount * RailHeight) / PanelCount`
  - `PanelPitch = PanelHeight + RailHeight`
  - `PanelY = DoorThickness - MoldingThickness - PanelThickness`
- **`Sketcher` (`MasterElevation`)**: An XZ master elevation sketch driven by `Parameters` expressions showing the outer door boundary, bottom rail, first panel opening, and first mid-rail pitch.
- **`PartDesign::Body` (unique parts)**:
  - `LeftStile`, `BottomRail`, `Rail`, `Panel`: XY rectangle sketches constrained by `Parameters` expressions and padded along `+Z`.
  - `PanelMolding`: XZ concentric-rectangle sketch (outer `OpeningWidth × PanelHeight`, inner inset by `MoldingWidth`), padded along `+Y` by `MoldingThickness`, followed by `PartDesign::Chamfer` (`MoldingBevel45`, equal-distance `9.0 mm` 45° bevel) on the 4 inner front edges.
- **`App::Link` (`RightStile`)**: Links `LeftStile` and places it at `Placement.Base.x = Parameters.DoorWidth - Parameters.StileWidth`.
- **`Draft` LinkArrays (`Rails`, `Panels`, `PanelMoldings`)**: `Draft.make_ortho_array(..., use_link=True)` along `+Z` with `NumberZ = Parameters.PanelCount` and `IntervalZ.z = Parameters.PanelPitch`.
- **`App::Part` (`DoorAssembly`)**: Groups `MasterElevation` and all frame/panel/molding objects into one clean assembly container.

## Verification
- `build.py` in `freecadcmd`:
  - `doc.recompute()` completes with zero invalid objects.
  - All shapes (`LeftStile`, `RightStile`, `BottomRail`, `Rail`, `Panel`, `PanelMolding`, `Rails`, `Panels`, `PanelMoldings`) pass `isValid()`.
  - `DoorAssembly` bounding box matches `762.0 × 46.3 × 1981.2 mm`.
  - Parametric resize test (`DoorWidth + 100 mm`, `DoorHeight + 150 mm`) recomputes cleanly with valid `PanelMoldings` and updated `Panels` width (`595.3 mm`), then restores nominal dimensions before saving `door-plans.FCStd`.
- GUI render: `preview.png` rendered via `tools/freecad_probe.py --gui`.

## What Napkin Needs to Produce a Similar Tree (G14)
1. **Driving `App::VarSet` parameters & derived formulas**: Napkin currently stores individual op values; to match this tree, user-named parameters and derived formulas (like `PanelHeight` from `DoorHeight` and `PanelCount`) need to live in a `Parameters` VarSet referenced by expressions.
2. **Parametric linear LinkArrays (`Draft` ortho array)**: Repeated rails, panels, and moldings are cleanest as a single `PartDesign::Body` + `Draft` LinkArray with expression-driven count and pitch, rather than N separate bodies.
3. **`App::Link` for identical parts**: Symmetrical stiles should share one `LeftStile` body via `App::Link` rather than duplicating geometry.
4. **Inner-loop `PartDesign::Chamfer`**: Beveled moldings require padding a two-loop sketch (outer + inner cutout) and chamfering the 4 inner front edges.
5. **`App::Part` assembly grouping**: Grouping the master sketch, stiles, rails, panels, and moldings under a top-level `App::Part` keeps the FreeCAD tree readable.
