# Edmund's Bed — FreeCAD 1.1.4 Reference Model

Source: `/Users/Will/Documents/SketchUp/edmunds bed.skp` (inspected with `probes/freecad-models/dump_source.py` and SketchUp C API vertex/transform inspection).

## Source Summary (in mm)

A lofted twin bed tucked into a room corner (`BedElevation = 1444.71 mm`, `CeilingHeight = 2438.40 mm` / 8 ft):

- **Mattress** (`971.55 × 1892.30 × 228.60 mm`, Twin 38.25" × 74.5" × 9")
- **Frame panels** (2×8 nominal, `50.80 × 190.50 mm` cross-section):
  - `SidePanel_Left` & `SidePanel_Right` (`1892.30 mm` long)
  - `EndPanel_Foot` & `EndPanel_Head` (`1073.15 mm` wide, spanning outside the side panels)
  - `EndPanel_Headrest` (`1073.15 mm` wide, mounted above the head panel and tilted `21.9°`)
- **Ceiling support posts** (`Post_Front` & `Post_Back`, `19.05 mm` / ¾" diameter cylindrical rods, `803.19 mm` tall from panel top `Z = 1635.21 mm` to ceiling `Z = 2438.40 mm`, inset `50.80 mm` from the inner end faces on the open right side)
- **Rope tie-down eyes** (`Eye` profile: `9.525 mm` / ⅜" thick, `6.35 mm` wide stem embedded `19.05 mm` into panel top, `12.65 mm` OD / `6.35 mm` ID ring centered `36.01 mm` above stem base):
  - 7 eyes along the open right side panel (`EyeSpacing = 180.60 mm`)
  - 5 eyes along the foot end panel (`EyeSpacing = 180.60 mm`)
  - *(Note: the `.skp` source had 3 accidental duplicate `eye` instances in `front eyes` and 2 in `front eyes#1`; the FreeCAD model uses clean unique arrays.)*
  - Room `wall`×2 and `Chris` figure omitted so the bed assembly is clear from all angles.

## FreeCAD 1.1.4 Architecture & Best Practices

1. **`App::VarSet` (`Parameters`)**: Single source of truth for mattress dimensions, panel stock size, bed elevation, ceiling height, headrest offset/tilt, post diameter/inset, and eye profile/array spacing.
2. **Master / Skeleton Sketches (`Sketcher::SketchObject`)**:
   - `MasterPlan` (XY plane): outer frame rectangle and inner mattress footprint driven by expressions on `Parameters`.
   - `MasterElevation` (YZ plane): vertical reference from `BedElevation + PanelHeight` to `CeilingHeight` at `PanelThickness + PostInsetFromEnd`.
3. **`PartDesign::Body` Primitives**:
   - `Mattress`, `SidePanel_Left`, `EndPanel_Foot`, `Post`, and `Eye` are each single-solid `PartDesign::Body` features with fully constrained sketches (`Sketch` + `Pad`, using `SideType = "Symmetric"` for `EyePad`).
4. **`App::Link` Reuse**:
   - `SidePanel_Right` links `SidePanel_Left`.
   - `EndPanel_Head` and `EndPanel_Headrest` link `EndPanel_Foot` (with `HeadrestTiltDeg` driving `Placement.Rotation.Angle`).
   - `Post_Back` links `Post`.
   - `Eye_EndTemplate` links `Eye` rotated `90°` around Z for the foot-panel array.
5. **`Draft` LinkArrays**:
   - `SideEyes` (`Draft.make_ortho_array(..., use_link=True)`) driven by `Parameters.SideEyeCount` (7) and `Parameters.EyeSpacing`.
   - `EndEyes` (`Draft.make_ortho_array(..., use_link=True)`) driven by `Parameters.EndEyeCount` (5) and `Parameters.EyeSpacing`.
6. **`App::Part` (`EdmundsBed`)**: Top-level assembly container holding the skeleton sketches, bodies, links, and arrays.

## Verification

- `python3 tools/freecad_probe.py probes/freecad-models/edmunds-bed/build.py`:
  - All objects valid (`State` has no `Invalid` entries), all solids `isValid()` with positive volume (`SideEyes`: 7 solids, `EndEyes`: 5 solids).
  - Parametric resize test (`MattressLength +200 mm`, `MattressWidth +150 mm`) updates `SidePanel_Left`, `EndPanel_Foot`, and `EndPanel_Head` placement cleanly, then restores nominal dimensions before saving `edmunds-bed.FCStd`.
  - Saved `edmunds-bed.FCStd` reopens and recomputes with zero errors.
- `python3 tools/freecad_probe.py --gui probes/freecad-models/edmunds-bed/preview.png probes/freecad-models/edmunds-bed/build.py -- --gui-prep`:
  - Renders `preview.png` in orthographic isometric view with wood/steel/fabric colors and skeleton sketches hidden.

## What Napkin Needs to Produce a Similar Tree (G14)

- **Parameter container (`App::VarSet`) + expression-driven dimensions**: Napkin currently stores model state in its own op journal and builds `PartDesign::Body` features per action; exposing key dimensions (mattress size, stock thickness, elevation) in a `VarSet` and binding pad lengths/placements via expressions would let a user resize the whole bed from one panel.
- **Angled / tilted placement on `App::Link` copies**: `EndPanel_Headrest` is a tilted `App::Link` to `EndPanel_Foot`; Napkin's copy/rotate workflow needs to preserve `App::Link` sharing when rotating a copy off-axis.
- **`Draft` LinkArray with `App::Link` template**: `EndEyes` arrays a rotated `App::Link` (`Eye_EndTemplate`) rather than duplicating the `Eye` body, keeping one editable `Eye` sketch for both arrays.
- **Ceiling / reference-plane snap for `Post`**: `PostPad.Length` is `CeilingHeight - BedElevation - PanelHeight` — a `PlaneFit` / stretch-to-plane operation to a ceiling reference plane would reproduce this naturally in Napkin's viewport.
