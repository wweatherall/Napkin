# Moravian Workbench — FreeCAD 1.1.4 Reference Model Notes

## Source Inspection
- **Source**: `/Users/Will/Documents/SketchUp/Moravian Workbench.skp`
- The `.skp` file contains both a knocked-down/stored group (`GROUP '(unnamed)'`) and an assembled `COMP 'Portable Moravian Bench'` (`2249.1 x 787.4 x 914.4 mm`, 60 component instances, 21 definitions).
- Direct SketchUp C API vertex inspection of the `Portable Moravian Bench` components revealed exact imperial woodworking dimensions:
  - **Overall**: `88"` (`2235.2 mm`) long × `24"` (`609.6 mm`) deep (`14"` front slab `Top` + `10"` `Tool Tray`, both `3.5"` / `88.9 mm` thick) × `36"` (`914.4 mm`) tall.
  - **Splayed trestle legs**: `LegHeight = 32.5"` (`825.5 mm`), `LegStockWidth = 4.0"` (`101.6 mm`), `LegThickness = 3.125"` (`79.375 mm`), splayed at **exactly `15.0°`** in XZ (`LegFootX = 4.0 / cos(15°) = 105.184 mm`, `LegSplayRun = 825.5 * tan(15°) = 221.192 mm`).
  - **Knock-down joinery**: `Front Stretcher` (`2.75"` thick × `4.0"` tall) and `Back Stretcher` (`2.50"` thick × `4.0"` tall) pass through `1.125"` (`28.575 mm`) through-mortises in the splayed legs and lock with four `8.75"` × `2.0"→1.01"` × `0.375"` `Tusk Wedge`s driven at `15°`.
  - **Leg Vise**: `8.0"` × `2.5"` × `28.74"` `Chop` with tapered top shoulders, `20.5"` parallel guide bar, `1.5"` screw (simplified to cylinder + hub), `15.25"` handle bar, and `2.75"` × `8.75"` × `22.72"` `Backer`.

## FreeCAD 1.1.4 Architecture & Workbenches Used
1. **`App::VarSet` (`Parameters`)**:
   - Single source of truth for all driving dimensions (`BenchLength`, `TopWidth`, `TrayWidth`, `TopThickness`, `BenchHeight`, `LegSplayAngle`, `TrestleSpanBottom`, `LongShoulderSpan`, `ViseX`, etc.) with derived expressions (`BenchDepth = TopWidth + TrayWidth`, `LegHeight = BenchHeight - TopThickness`, `TrestleSpanBottom = BenchLength - LeftOverhang - RightOverhang`).
2. **Master Skeleton Sketches (`Sketcher::SketchObject`)**:
   - `MasterSideSkeleton` (`XZ_Plane`) and `MasterEndSkeleton` (`YZ_Plane`) capture the benchtop footprint, `15°` splayed leg envelopes, and overall depth split, all expression-bound to `Parameters`.
3. **`PartDesign::Body` (`Parts` template group + unique bench parts)**:
   - Unique parts (`Top_Body`, `ToolTray_Body`, `Leg_Body`, `ShortTopStretcher_Body`, `MidShortStretcher_Body`, `ShortBottomStretcher_Body`, `FrontStretcher_Body`, `BackStretcher_Body`, `TuskWedge_Body`, `Backer_Body`, `ViseChop_Body`, `ViseScrew_Body`, `ViseHandle_Body`) built with parametric `Sketcher` profiles, `Pad` (`SideType = "Symmetric"` where centered), and `Pocket` cuts for the tool tray recess, leg through-mortises, and tusk-wedge mortises.
   - Note: `Leg_Body` uses `DistanceX` (`LegFootX`, `LegSplayRun`) and `DistanceY` (`LegHeight`) rather than a signed `Angle` constraint to avoid Sketcher angle-flip ambiguity across recomputes.
4. **FreeCAD 1.1 `Assembly` Workbench (`Assembly::AssemblyObject` + `Assembly::JointGroup`)**:
   - `LegAssembly_Left` is an `Assembly::AssemblyObject` containing `App::Link` instances (`Leg_FL`, `Leg_BL`, `ShortTopStretcher_L`, `MidShortStretcher_L`, `ShortBottomStretcher_L`) plus a `Joints` (`Assembly::JointGroup`) with `JointObject.GroundedJoint` on `Leg_FL` (MbD solver converges in `0` iterations).
   - `LegAssembly_Right` is an `App::Link` to `LegAssembly_Left` rotated `180°` around Z and translated by `(LeftOverhang + TrestleSpanBottom, BenchDepth, 0)`—automatically flipping the `15°` leg splay outward to `+X` while reusing the entire sub-assembly.
   - `LegVise` is an `Assembly::AssemblyObject` containing `App::Link` instances of `Chop`, `Screw`, and `Handle`, grounded on `Chop` via `JointObject.GroundedJoint`.
   - `TuskWedge_FL..BR` are four `App::Link` instances of `TuskWedge_Body` tilted `±15°` and expression-placed inside the four long-stretcher mortises.
5. **Top-Level `App::Part` (`MoravianWorkbench`)**:
   - Organizes all bench parts, assemblies, and `TuskWedges` cleanly without `App::DocumentObjectGroup` scope warnings.

## Verification Results
- `verify_model()` confirmed **13 valid `PartDesign::Body` solids** and **0 errors** across `212` document objects.
- **Parametricity check**: Increasing `BenchLength` by `+300 mm` (`2235.2 → 2535.2 mm`) and `BenchHeight` by `+50 mm` (`914.4 → 964.4 mm`) updated `Top_Body`, `ToolTray_Body`, `Leg_Body`, `FrontStretcher_Body`, `BackStretcher_Body`, `LegAssembly_Right`, and all 4 `TuskWedge`s cleanly on `doc.recompute()`.
- **Reopen check**: Saved `moravian-workbench.FCStd` at nominal dimensions, reopened it in `freecadcmd`, and confirmed `doc.recompute()` returned `0` with `0` invalid objects.
- Rendered `preview.png` via `tools/freecad_probe.py --gui`.

## What Napkin Needs to Produce a Similar Tree (G14)
1. **`App::VarSet` + expression wiring**: Napkin's typed-value inputs (G06) should map named dimensions into an `App::VarSet` so changing a bench length or leg splay updates dependent bodies and placements.
2. **`App::Link` + `180°` Z-rotation / mirror for symmetric sub-assemblies**: A trestle leg assembly (`LegAssembly_Left`) should be instanced once and mirrored/rotated (`LegAssembly_Right`) via `App::Link` rather than duplicating geometry.
3. **Angled mortise-and-tenon / tusk-wedge planes**: Cutting through-mortises on a `15°` splayed leg and placing `15°` tilted wedges requires datum/sketch planes or angled local coordinates aligned to the splay angle rather than axis-aligned boxes.
4. **Sub-assembly containers (`Assembly::AssemblyObject` or `App::Part`)**: Grouping `LegAssembly` and `LegVise` into collapsible sub-assemblies keeps the FreeCAD tree human-readable (G14) and lets a user move or hide the whole vise or trestle as one unit.
