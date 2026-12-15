# Moravian Workbench — FreeCAD 1.1.4 Reference Model Notes

## Source Inspection
- **Source**: `/Users/Will/Documents/SketchUp/Moravian Workbench.skp` (`COMP 'Portable Moravian Bench'`, `2249.1 × 787.4 × 914.4 mm`)
- Direct `SketchUpAPI` vertex/face inspection of every component instance in `Portable Moravian Bench` (shifted to bench origin `(0, 0, 0)` at front-left of `Top` and floor bottom of `Leg`, removing the `.skp` file's `+6.381 mm` world Z offset) established exact woodworking geometry and joinery:
  - **Overall**: `88"` (`2235.2 mm`) long × `24"` (`609.6 mm`) deep (`14"` / `355.6 mm` front slab `Top` + `10"` / `254.0 mm` `Tool Tray`, both `3.5"` / `88.9 mm` thick) × `36"` (`914.4 mm`) tall.
    - `Top` (`11` faces) carries an underside blind mortise (`X=[405.563..524.896]`, `Y=[25.4..44.45]`, `22.225 mm` / `7/8"` deep) for the vise `Backer`'s top tenon.
    - `Tool Tray` (`12` faces in SketchUp, `10` clean B-Rep faces in FreeCAD) has `1.0"` (`25.4 mm`) left, right, back walls and floor, open on the front (`Y = 355.6 mm`) against `Top`.
  - **Splayed trestle legs (`Leg`)**: `LegHeight = 32.5"` (`825.5 mm`), `LegStockWidth = 4.0"` (`101.6 mm` perpendicular to leg edges), `LegThickness = 3.125"` (`79.375 mm` along Y), splayed at **exactly `15.0°`** in XZ (`LegFootX = 105.184 mm`, `LegSplayRun = 221.192 mm`, `LeftOverhang = 79.187 mm`, `RightOverhang = 430.792 mm`, `TrestleSpanBottom = 1725.221 mm`).
    - Each leg carries **four** joinery cuts matching SketchUp's 23-face geometry:
      1. Enclosed through-mortise for the long stretcher tenon (`Y = [15.875..44.450]` on front legs, mirrored `Y = [565.150..593.725]` on back legs; `Z = [184.369..285.969]`).
      2. Open-top through-bridle slot (`v = [1.25"..2.75"]`, `u >= 781.832 mm`) for `ShortTopStretcher`.
      3. Through-mortise (`v = [0.75"..1.625"]`, `u = [488.145..565.933 mm]`) for `MidShortStretcher`.
      4. Half-blind dovetail socket on the outer splayed face (`v = [0..1.0"]`, from inner leg face `Y = 79.375` inward to `Y = 25.4`, neck `1-1/16"` flaring to `2-5/16"` tail) for `ShortBottomStretcher`.
  - **Short stretchers (all aligned to the `15°` leg splay)**:
    - `ShortTopStretcher`: `2.0"` (`50.8 mm`) center beam (`v = [1.0"..3.0"]`) with `1.5"` (`38.1 mm`) through-bridle tenons flush with front/back faces (`Y = [0..609.6]`), top cut horizontal flush at `Z = 825.5 mm`.
    - `MidShortStretcher`: `1-5/8"` (`41.275 mm`) × `3-1/16"` (`77.788 mm`) rail flush with the outer splayed face (`v = 0`), stepping to `7/8"` (`22.225 mm`) through-tenons (`v = [0.75"..1.625"]`).
    - `ShortBottomStretcher`: `1.0"` (`25.4 mm`) × `2-9/16"` (`65.088 mm`) rail flush with the outer splayed face (`v = 0`) with symmetric half-blind dovetail tails spanning `Y = [25.4..584.2]`.
  - **Long stretchers (`FrontStretcher` & `BackStretcher`)**: `1911.35 mm` (`75.25"`) total length (`X = [-13.878..1897.472]`), `Z = [184.369..285.969]` (`4.0"` tall), `2.75"` (`69.85 mm`) front / `2.50"` (`63.5 mm`) back center beams with **true `15°` angled shoulders** seating flush against the inner faces of the splayed legs, `1.125"` (`28.575 mm`) integral through-tenons overhanging `9.75"` (`247.65 mm`) past the inner leg faces, and **angled tusk-wedge mortises** (`3/8"` wide, inner wall parallel to the `15°` leg outer face with `3/16"` drawbore clearance inside the leg, outer wall angled at `10.462° = 15° - 4.538°` coplanar with the tusk wedge taper). `FrontStretcher` also has a `7/8"` deep top mortise (`X = [328.046..524.896]`, `Y = [25.4..44.45]`) for `Backer`'s bottom tenons.
  - **Tusk wedges (4×)**: `8.75"` (`222.25 mm`) straight inner face × `3/8"` (`9.525 mm`) thick, `2.0"` (`50.8 mm`) wide head tapering `5/8"` over `7-7/8"` (`4.538°`) with rounded outer corners (`7/16"` top fillet, `10.04 mm` tip fillet), seated at `±15°` flush against the outer leg faces and outer mortise walls.
  - **Leg Vise & Backer**:
    - `Backer`: `X = [315.346..537.596]` (`8.75"` wide), `Y = [0..69.85]` (`2.75"` thick), `Z = [285.969..825.5]`, angled top-left edge flush against `Leg_FL`'s inner `15°` face from `Z = 488.805` to `825.5`, top tenon (`18.57 mm` tall) into `Top`, split bottom tenons (`3/4"` tall) into `FrontStretcher`, `1" × 2"` parallel-guide slot, and `2.25"` (`57.15 mm`) screw through-bore at `(X = 423.296, Z = 685.8)`.
    - `Chop`: `8.0"` × `2.5"` × `730.031 mm` (`Z = [184.369..914.4]`), `1" × 6.5"` bottom side tapers, top front bevel (`1.25"` flat top edge) with symmetric triangular corner bevels, `2.25"` screw clearance bore, and `1" × 2" × 18"` (`457.2 mm`) parallel guide bar riding flush on `FrontStretcher` through `Backer`.
    - `Screw`: `2.25"` (`57.15 mm`) × `18.5"` (`469.9 mm`) shaft with a smooth `2.5"` (`63.5 mm`) journal through `Chop` and parametric **2-TPI (`0.5"` / `12.7 mm` pitch) wooden V-threads** (`0.25"` radial depth, `1.75"` minor diameter, truncated flat crest/root) cut via `PartDesign::SubtractiveHelix`, `3.75"` (`95.25 mm`) across-corners × `4.5"` (`114.3 mm`) hexagonal hub, and `30°` through-bore (`35.0 mm`) for the handle.
    - `Handle`: `16.875"` (`428.625 mm`) regular octagonal bar (`1.375"` / `34.925 mm` across corners) passing through the hub at `30°`.

## FreeCAD 1.1.4 Architecture & Fixes (H585)
1. **`App::VarSet` (`Parameters`) + Top-Down Master Skeletons (`MasterSideSkeleton`, `MasterEndSkeleton`)**:
   - `Parameters` holds all driving woodworking dimensions and derived trig/wedge-intersection expressions.
   - `MasterSideSkeleton` (`XZ`) and `MasterEndSkeleton` (`YZ`) constrain the benchtop, `15°` splayed leg envelopes (`LegStockWidth` perpendicular to leg edges), and long-stretcher shoulder bounds, exposing named driven (reference) constraints (`LegFootX`, `LegSplayRun`, `LeftLegInnerTopX`, `LongShoulderBottomX0`, `LongShoulderBottomSpan`, `LongShoulderTopSpan`, `BenchDepth`, `TopWidth`, `TrayWidth`) that directly drive downstream `PartDesign::Body` sketches and placements in a clean DAG.
2. **100% Fully Constrained Sketches & Leg-Aligned Local Planes**:
   - Every `Sketcher::SketchObject` in the document (`43/43`) is `FullyConstrained == True` and `State == ['Up-to-date']`, with consumed sketches and construction planes hidden so the saved `.FCStd` opens cleanly.
   - Rotating `XZ_Plane` by `-LegSplayAngle` around local Z maps sketch `(x, y)` directly to leg-aligned `(v, u)` for `TopBridleSlot`, `MidStretcherMortise`, `ShortTopStretcher_Body`, and `MidShortStretcher_Body`.
   - Rotating `YZ_Plane` by `+LegSplayAngle` around local X maps sketch `(x, y)` directly to `(Y, u)` on the outer splayed face so both the leg's `BottomDovetailSocket` and `ShortBottomStretcher_Body` (built at real `Y = [25.4..584.2]` with identity body placement so `App::Link` loses no offset) are single 2D sketches!
3. **Proper Y-Mirroring & Assembly Instancing**:
   - `Leg_Mirrored` (`Part::Mirroring` across XZ) mirrors all `Leg_Body` features cleanly with valid positive volume and normals; `Leg_BL` links `Leg_Mirrored` at `Y = BenchDepth`, aligning the back long-stretcher mortise and back dovetail socket accurately.
   - Because `LegAssembly_Left` (`Assembly::AssemblyObject` + `JointGroup`) is Y-symmetric, `LegAssembly_Right` (`App::Link` rotated `180°` around Z) automatically mirrors all 5 parts onto the right trestle with zero negative scale.
   - All 4 `TuskWedge` instances (`App::Link` to `TuskWedge_Body`) bind both position and rotation expressions to `Parameters.LegSplayAngle`.
4. **Direct Output Path**:
   - `build.py` saves directly to `04_Napkin_Drawings/moravian-workbench.FCStd`.

## Verification Results
- **Object & Constraint Check**: `13` valid single-solid `PartDesign::Body` parts, **`43/43` `Sketcher::SketchObject`s `FullyConstrained == True`**, `0` errors / `Invalid` / `Touched` states across `251` objects.
- **Zero Collisions**: Pairwise B-Rep `common()` intersection check across all **`22` assembled solids (`231` pairs)** confirmed **`0` unintended solid-solid intersections** (`< 1.0 mm³`) at nominal dimensions AND at both deformed parametric states.
- **SketchUp Accuracy**: Every one of the `22` assembled solids matches its SketchUp `Portable Moravian Bench` bounding box to `<= 0.02 mm`.
- **Parametricity Checks**:
  1. `BenchLength`: `2235.2 → 2535.2 mm` (`+300 mm`) & `BenchHeight`: `914.4 → 964.4 mm` (`+50 mm`) — all bodies, stretchers, assemblies, and wedges updated cleanly with `43/43` sketches `FullyConstrained` and `0` collisions.
  2. `LegSplayAngle`: `15° → 12°` & `ViseChopW`: `203.2 → 228.6 mm` (`+1"`) — leg splay, all 3 short stretchers, angled long-stretcher shoulders, angled wedge mortises, 4 tusk wedges, backer angled edge, chop, guide bar, threaded screw, and mortises all updated cleanly with `43/43` sketches `FullyConstrained` and `0` collisions.
- **Reopen Check**: Reopened `04_Napkin_Drawings/moravian-workbench.FCStd` in `freecadcmd` and confirmed `doc.recompute() == 0`, `0` errors/Touched states, and `43/43` sketches `FullyConstrained == True`.
- **Visual Inspection**: Rendered `preview.png` (plus front, front-left 3/4, front-right 3/4, and bottom inspection views) via `tools/freecad_probe.py --gui`, confirming crisp bridle/mortise/dovetail joinery, flush angled stretchers and wedges, and complete leg vise geometry with no protruding corners, gaps, or stray wireframes.

## What Napkin Needs to Produce a Similar Tree (G14)
1. **`App::VarSet` + Master Skeleton reference constraints**: Driving dimensions in `App::VarSet` feeding a master layout sketch whose driven reference dimensions feed downstream bodies keeps complex angled joinery (like `15°` trestle legs) in a clean top-down DAG without duplicating trig everywhere.
2. **Angled face/datum sketch frames**: Working directly in a leg-aligned `(v, u)` or outer-face `(Y, u)` frame turns splayed bridle joints, through-mortises, and half-blind dovetails into simple 2D sketches instead of awkward 3D boolean hacks.
3. **Mirroring (`Part::Mirroring`) vs `180°` `App::Link` rotation**: Asymmetric mirrored left/right parts (like `Leg_FL` vs `Leg_BL`) need a real mirror (`Part::Mirroring`) rather than translation, while a Y-symmetric sub-assembly (`LegAssembly_Left`) can be reused on the opposite end via a `180°` Z-rotated `App::Link`.
4. **Consistent `App::Link` identity-placement templates**: Any body meant to be instanced via `App::Link` must encode its local geometry offsets in its sketches (not on `Body.Placement`), because `App::Link` overrides `Placement` at the instance level.
