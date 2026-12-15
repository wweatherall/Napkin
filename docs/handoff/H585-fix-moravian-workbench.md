### H585 — Fix FreeCAD reference model: Moravian Workbench

Author: gemini-cedar-1215-0831 | Date: 2026-12-15 | Status: open | For: large, gemini
Kind: research
References: G14, H583, William 2026-12-15.
Touches: probes/freecad-models/moravian-workbench/build.py, 04_Napkin_Drawings/moravian-workbench.FCStd, probes/freecad-models/moravian-workbench/preview.png, probes/freecad-models/moravian-workbench/notes.md

Today:
H583 (built by `gemini-4-hydrogen-medium`) created `probes/freecad-models/moravian-workbench/build.py` and `04_Napkin_Drawings/moravian-workbench.FCStd` (moved there in `36691cb5`), but inspecting the model against `/Users/Will/Documents/SketchUp/Moravian Workbench.skp` (`Portable Moravian Bench`) and `preview.png` shows multiple geometry, joinery, and sketch-constraint defects:
1. **Unconstrained & untouched sketches**: Five sketches are not fully constrained (`TuskWedgeProfile`, `ChopProfile`, `ScrewShaftProfile`, `ScrewHubProfile`, `HandleProfile`), two remain `['Touched']` (`LegProfile`, `ChopProfile`), and `MasterSideSkeleton`/`MasterEndSkeleton` aren't actually driving the part geometry cleanly.
2. **Short stretchers (`ShortTopStretcher_Body`, `MidShortStretcher_Body`, `ShortBottomStretcher_Body`)**: Built as axis-aligned rectangles instead of matching the 15° leg splay / SketchUp profiles, so their corners poke straight out through the angled leg faces in `preview.png`. `ShortBottomStretcher_Body` set `Placement.Base.y = 25.4`, which `App::Link` (`ShortBottomStretcher_L`) silently discarded—leaving it flush with the front on the left trestle and leaving a 50.8 mm gap on the front-right trestle—and its X position is 25 mm off from SketchUp (`[9.2..50.6]` local vs `[34.2..75.6]`).
3. **Long stretchers (`FrontStretcher_Body`, `BackStretcher_Body`)**: `build.py` commented "pocket the 15-deg cheeks!" and never did, so the thick center beam collides straight into the 15° splayed legs. Total length is 137 mm too short (`1774.6 mm` vs SketchUp's `1911.3 mm`, `X=[-13.9..1897.5]` relative to Top left). `BackStretcher_Body`'s tenon (`Y=[562.0..590.6]`) misses `Leg_BL`'s mortise (`Y=[546.1..574.7]`) by 15.9 mm because `Leg_BL` was not mirrored/matched. Tusk-wedge mortise holes are vertical cuts instead of angled 15° to match the tusk wedges.
4. **Splayed legs (`Leg_Body`, `Leg_FL`, `Leg_BL`)**: `LongTenonMortise` is a 400 mm wide horizontal slot slicing across the leg; needs to match SketchUp's actual leg geometry (23 faces, mortises/dadoes/tenons, with `Leg_BL` mirrored/oriented so front and back stretchers seat cleanly).
5. **Tusk wedges (`TuskWedge_Body` + 4 links)**: Unconstrained profile; placements on left and right trestles do not seat cleanly through angled 15° mortises flush against the outer faces of the splayed legs.
6. **Leg Vise & Backer (`LegVise`, `Backer_Body`)**: `Backer_Body` is a hardcoded, non-parametric rectangle at the wrong X (`[330..552.2]` vs SketchUp `[315.4..537.6]` relative to Top) colliding 25 mm into `Top_Body` with no mortise, missing its real 57-face shape (top tenon, screw bore, parallel-guide slot). `ChopProfile` ignores `Parameters.ViseChopW`/`ViseChopH` and all vise sketches are unconstrained.
7. **Top & Tool Tray (`Top_Body`, `ToolTray_Body`)**: Verify exact SketchUp faces/profiles (11 faces for `Top`, 12 faces for `Tool Tray`—wall thicknesses, open edge, mortises/rabbets) and match them accurately.
8. **Output path**: `build.py` still writes `probes/freecad-models/moravian-workbench/moravian-workbench.FCStd` instead of `04_Napkin_Drawings/moravian-workbench.FCStd`.

Reading path:
1. `probes/freecad-models/dump_source.py` and `probes/freecad-models/dump_skp.c` — inspect `/Users/Will/Documents/SketchUp/Moravian Workbench.skp` (`Portable Moravian Bench`) and query exact component vertices/faces via `SketchUpAPI` (same `clang -arch x86_64 -framework SketchUpAPI` setup as `dump_source.py`).
2. `probes/freecad-models/moravian-workbench/build.py` and `probes/freecad-models/moravian-workbench/notes.md` — current H583 implementation.
3. `tools/freecad_probe.py` — running `build.py` in `freecadcmd` and rendering `--gui` screenshots.

Request:
1. Inspect the exact vertex/face geometry of every component in `Portable Moravian Bench` inside `/Users/Will/Documents/SketchUp/Moravian Workbench.skp` (`Top`, `Tool Tray`, `Leg`, `Short Top Stretcher`, `Mid Short`, `Short Bottom Stretcher`, `Front Stretcher`, `Front Stretcher#1`, `tusk wedge`, `Backer`, `Chop`, `Screw`, `Handle`).
2. Fix `probes/freecad-models/moravian-workbench/build.py` so it builds an accurate, clean, idiomatic FreeCAD 1.1.4 parametric model matching the SketchUp source and saves it directly to `04_Napkin_Drawings/moravian-workbench.FCStd`:
   - Fix all 8 defects listed in Today above:
     - Every `Sketcher::SketchObject` in the document must be `FullyConstrained == True` and `State == ['Up-to-date']` after recompute (no unconstrained polygons or circles, no `Touched` sketches).
     - Match SketchUp's 15° splayed legs, angled short stretchers (flush with the splayed legs, `ShortBottomStretcher` centered properly in Y on both left and right trestles), 1911.3 mm long stretchers with true 15° angled shoulders and 15° angled tusk-wedge mortises, properly aligned/mirrored `Leg_BL` mortise for `BackStretcher`, and 4 tusk wedges seated cleanly through the mortises against the outer leg faces.
     - Match SketchUp's `Backer` (parametric placement and cutouts, properly tenoned/mortised into `Top` without unintended overlap), `LegVise` (`Chop`, `Screw`, `Handle`—all fully constrained and parametric), `Top`, and `Tool Tray`.
     - Verify zero unintended solid-solid intersections/collisions between mating parts (except intentional press/tenon seating if any, which should have matching mortises).
3. Verify in `verify_model()`:
   - 0 invalid objects, 0 `Error`/`Touched` states, every `PartDesign::Body` solid valid, and every `Sketcher::SketchObject` `FullyConstrained == True`.
   - Parametricity check across `BenchLength`, `BenchHeight`, and `LegSplayAngle` (or `ViseChopW`), confirming all dependent bodies, stretchers, assemblies, and wedges update cleanly, then restoring nominal dimensions.
   - Reopen `04_Napkin_Drawings/moravian-workbench.FCStd` in `freecadcmd` and confirm `doc.recompute() == 0` with 0 errors and all sketches still `FullyConstrained`.
4. Render `probes/freecad-models/moravian-workbench/preview.png` via `tools/freecad_probe.py --gui` and visually inspect it (plus temporary front/side/rear views in scratch if needed) to confirm every joint, stretcher, wedge, and vise part looks right with no protruding corners or gaps.
5. Update `probes/freecad-models/moravian-workbench/notes.md` to document the corrected geometry, joinery, and verification results.

Checks: Run `build.py` via `tools/freecad_probe.py`, confirm `04_Napkin_Drawings/moravian-workbench.FCStd` opens and recomputes with 0 errors and all sketches `FullyConstrained == True`, visually verify `probes/freecad-models/moravian-workbench/preview.png`, and run `tools/TEST_YOUR_CODE_FAST.sh`.
