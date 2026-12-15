# Garage Japanese Insulation Under Rafters — FreeCAD 1.1.4 Reference Model (H584)

Source: `/Users/Will/Documents/SketchUp/AutoSave_garage japanese insulation under rafters_2.skp`

## Summary of Structure & Roof Build-Up
- **Footprint & Timber Frame (`01_Structure`)**: 22 ft × 14 ft (`6705.6 × 4267.2 mm`) Japanese-style post-and-beam garage, `2311.4 mm` post height, `139.7 mm` (6×6) posts, `190.5 mm` wall plates with `406.4 mm` (16 in) gable overhangs, 2 ceiling beams, 2 tie/log beams, 11 ft garage door + headers, 4:12 beveled ridge & secondary purlins, and 18 queen posts (`4×4`).
- **T&G Plank Decking (`02_Planks_Decking`)**: 54 × 2 = 108 sloped 1×6 T&G roof planks (`139.7 mm` pitch × `19.1 mm` thick) laid directly over the ridge/purlins/plates, plus 18 × 2 = 36 horizontal 1×6 wall planks on the South wall.
- **Vapour Barrier (`03_Vapour_Barrier`)**: Continuous membrane on both roof slopes above the 1×6 decking.
- **Insulation & 2×6 Build-Up (`04_Insulation_BuildUp`)**: 2×6 (`38.1 × 139.7 mm`) gable-end sleepers framing `139.7 mm` (5.5 in) roof insulation on both slopes, plus 6 Thermax/Styrofoam `2400 × 70 × 1200 mm` panels (`3 × 2` array) on the South wall.
- **Rafters (`05_Rafters`)**: 28 rafters (`76.2 × 88.9 mm`, 13 arrayed at `609.6 mm` / 24 in OC + 1 east/west gable rafter per slope) with `406.4 mm` (16 in) eave overhang and plumb ridge cut.
- **Exterior Cladding (`06_Exterior_Cladding`)**: Roof sheathing/shingles above the rafters and South wall exterior siding.

## FreeCAD Workbenches & Patterns Used
- **`App::VarSet` (`Parameters`)**: Single source of truth for all building dimensions, roof pitch (`RoofPitch = 4/12`), layer thicknesses, and array counts (`PlankCount`, `RafterCount`, `WallPlankRows`).
- **`Sketcher` (`MasterCrossSection`, `MasterPlan`)**: Parametric YZ cross-section driving wall height, building width, roof pitch, and eave overhang, plus XY structural footprint.
- **`PartDesign::Body`**: Parametric templates (`PostTemplate`, `RoofPlankTemplate`, `WallPlankTemplate`, `WallThermaxTemplate`, `RafterTemplate`, beveled `RidgeBeam` & `SecondaryPurlin_South`, etc.) with expression-bound dimensions and placements.
- **`Draft.make_ortho_array(..., use_link=True)` + `App::Link`**: Lightweight link-based arrays for the 108 roof planks, 36 wall planks, 26 arrayed rafters, and 6 Thermax panels, plus `App::Link` mirrors (`180°` Z-rotation) for the North roof slope and repeated posts/queen posts.

## Layer Visibility Organization
Each architectural peel-back layer is an `App::Part` container at document root:
1. `01_Structure`
2. `02_Planks_Decking`
3. `03_Vapour_Barrier`
4. `04_Insulation_BuildUp`
5. `05_Rafters`
6. `06_Exterior_Cladding`

Toggling any `App::Part` in the model tree peels back that entire construction layer cleanly without touching individual instances.

## Recompute Performance & Verification
- **Objects**: 321 FreeCAD objects (118 checked solid/link/array shapes, ~220+ arrayed instances total).
- **Initial recompute**: `76.6 ms`, `0` invalid shapes, `0` errors.
- **Parametricity check** (tweak `RoofPitch` `4:12 → 6:12` and `RafterSpacing` `609.6 → 700.0 mm`, recompute, verify `RidgeBeam.Placement.Base.z`, `Rafters_South_Array.Shape.BoundBox.XMax`, and `RoofPlanks_South_Array.Shape.BoundBox.ZMax`, then restore):
  - Tweak recompute: `62.0 ms`
  - Restore recompute: `58.7 ms`
- **Reopen check**: Reopening `garage-japanese-insulation.FCStd` in `freecadcmd` and running `doc.recompute()` succeeded with `321` objects and `0` errors.

## Implications for Napkin (G14)
To produce a clean, human-editable FreeCAD tree like this from Napkin:
1. **Link-based arrays (`Draft::OrthoArray` with `use_link=True`)**: Arraying 54+ planks or 13+ rafters via `App::Link` keeps full-document recompute under `80 ms` instead of duplicating BRep solids.
2. **`App::Part` layer containers**: Grouping structural, decking, insulation, and rafter assemblies into `App::Part` containers gives SketchUp-style peel-back layer visibility natively in FreeCAD.
3. **Slope-referenced expressions**: Roof layers stack along the normal (`thickness / cos(atan(RoofPitch))`) from a shared `App::VarSet` pitch and wall-height datum so changing pitch moves every layer together without gaps or collisions.
