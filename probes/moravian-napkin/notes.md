# Moravian Workbench — Napkin Model Notes (H606 / T379)

![Napkin viewport preview](preview.png)

## Build Provenance & Output Paths
- **Base revision**: `c0ef8d3d` (`T380–T384: queue smaller document and tool implementations, share H605 visibility`), branch `gemini/h606-moravian-napkin`
- **Runtime**: FreeCAD `1.1.4` (`freecadcmd`) + Godot `4.6.1` (Compatibility / Metal on Apple M1)
- **Construction method**: 100% native Napkin operation pipeline (`109` contract-validated ops applied through `worker/session.py` `Session.sync(ops)` and saved via `Session.save()`). Zero direct FreeCAD geometry calls, zero copied/imported solids from the reference model, zero app changes.
- **Outputs**:
  - Model (with embedded journal): `04_Napkin_Drawings/moravian-workbench-napkin.FCStd` (`410,620` bytes, `NapkinRev=1`, `NapkinUnits=in-frac:1/16`, `NapkinJournal` format `napkin-journal/0.2`)
  - Portable op list: `probes/moravian-napkin/ops.json`
  - Reproducible builder: `probes/moravian-napkin/build.py`
  - Viewport preview & live-edit check script: `probes/moravian-napkin/capture_preview.gd`
  - Napkin viewport preview: `probes/moravian-napkin/preview.png`

> **A44 Journal Convention Note**: Under decision A44 (`worker/session.py:609-612`, `worker/update_old_files.py:44-53`), Napkin embeds its journal inside the `.FCStd` (`Document.xml` Meta `NapkinJournal`, format `napkin-journal/0.2`) and **refuses to open** any model that has a legacy `<model>.napkin.json` sidecar beside it (`OLD_FILE_MSG`). Although `README.txt` still mentions an adjacent `.napkin.json`, no `04_Napkin_Drawings/moravian-workbench-napkin.napkin.json` sidecar was placed beside the `.FCStd` so that Napkin opens the model cleanly; the portable op log lives at `probes/moravian-napkin/ops.json`.

## Overall Dimensions & Placement
- **Coordinate frame**: Z-up millimetres internally, display units set to `in-frac:1/16`. Origin `(0, 0, 0)` sits at the front-left corner of `Top` and floor bottom of `Leg`, matching `04_Napkin_Drawings/moravian-workbench.FCStd` to `<= 0.01 mm`.
- **Benchtop envelope**: `88"` (`2235.2 mm`) long × `24"` (`609.6 mm`) deep (`14"` / `355.6 mm` front slab `Top` + `10"` / `254.0 mm` recessed `Tool Tray`, both `3.5"` / `88.9 mm` thick) × `36"` (`914.4 mm`) tall.
- **Full assembled envelope** (including overhanging long-stretcher through-tenons and leg vise hub):
  - `X = [-13.877, 2235.200]` → `2249.077 mm` (`88.546"`)
  - `Y = [-177.800, 609.600]` → `787.400 mm` (`31.000"`)
  - `Z = [0.000, 914.400]` → `914.400 mm` (`36.000"`)
- **Sub-assemblies** (`make_assembly`): `Left Trestle` (5 parts), `Right Trestle` (5 parts), `Leg Vise` (3 parts), `Tusk Wedges` (4 parts); plus `Top`, `Tool Tray`, `Front Stretcher`, `Back Stretcher`, and `Vise Backer`.

## Component Inventory (22 Visible Solids)

| Part Name | BodyId | Relationship (G04) | Assembly | Wood | Faces | Volume (mm³) | World Bounds X / Y / Z (mm) | Match vs Ref |
|---|---|---|---|---|---:|---:|---|---|
| `Top` | `b_top` | `PartDesign::Body` | — | Hard Maple | 11 | 70,610,496.1 | `[0.000,2235.200]` / `[0.000,355.600]` / `[825.500,914.400]` | Exact (`0.0 mm³`) |
| `Tool Tray` | `b_tray` | `PartDesign::Body` | — | Hard Maple | 10 | 18,763,188.3 | `[0.000,2235.200]` / `[355.600,609.600]` / `[825.500,914.400]` | Exact (`0.0 mm³`) |
| `Leg FL` | `b_leg_fl` | Master `PartDesign::Body` | `Left Trestle` | White Oak | 22 | 6,129,436.6 | `[79.187,405.563]` / `[0.000,79.375]` / `[0.000,825.500]` | Exact (`-0.1 mm³`) |
| `Leg BL` | `b_leg_bl` | Live `Part::Mirroring` of `b_leg_fl` | `Left Trestle` | White Oak | 22 | 6,129,436.6 | `[79.187,405.563]` / `[530.225,609.600]` / `[0.000,825.500]` | Exact (`-0.1 mm³`) |
| `Leg BR` | `b_leg_br` | Live 180° `App::Link` of `b_leg_fl` | `Right Trestle` | White Oak | 22 | 6,129,436.6 | `[1478.032,1804.408]` / `[530.225,609.600]` / `[0.000,825.500]` | Exact (`-0.1 mm³`) |
| `Leg FR` | `b_leg_fr` | Live `Part::Mirroring` of `b_leg_br` | `Right Trestle` | White Oak | 22 | 6,129,436.6 | `[1478.032,1804.408]` / `[0.000,79.375]` / `[0.000,825.500]` | Exact (`-0.1 mm³`) |
| `Short Top Stretcher L` | `b_st_l` | Master `PartDesign::Body` | `Left Trestle` | White Oak | 14 | 2,501,409.1 | `[306.075,379.267]` / `[0.000,609.600]` / `[735.470,825.500]` | Exact (`0.0 mm³`) |
| `Short Top Stretcher R` | `b_st_r` | Live 180° `App::Link` of `b_st_l` | `Right Trestle` | White Oak | 14 | 2,501,409.1 | `[1504.328,1577.520]` / `[0.000,609.600]` / `[735.470,825.500]` | Exact (`0.0 mm³`) |
| `Mid Short Stretcher L` | `b_ms_l` | Master `PartDesign::Body` | `Left Trestle` | White Oak | 10 | 1,721,986.0 | `[205.528,265.530]` / `[0.000,609.600]` / `[460.829,546.649]` | Exact (`0.0 mm³`) |
| `Mid Short Stretcher R` | `b_ms_r` | Live 180° `App::Link` of `b_ms_l` | `Right Trestle` | White Oak | 10 | 1,721,986.0 | `[1618.065,1678.067]` / `[0.000,609.600]` / `[460.829,546.649]` | Exact (`0.0 mm³`) |
| `Short Bottom Stretcher L` | `b_sb_l` | Master `PartDesign::Body` | `Left Trestle` | White Oak | 14 | 862,881.3 | `[88.429,129.809]` / `[25.400,584.200]` / `[27.916,97.360]` | Exact (`0.0 mm³`) |
| `Short Bottom Stretcher R` | `b_sb_r` | Live 180° `App::Link` of `b_sb_l` | `Right Trestle` | White Oak | 14 | 862,881.3 | `[1753.786,1795.166]` / `[25.400,584.200]` / `[27.916,97.360]` | Exact (`0.0 mm³`) |
| `Front Stretcher` | `b_front_str` | `PartDesign::Body` | — | White Oak | 27 | 11,196,171.2 | `[-13.877,1897.472]` / `[0.000,69.850]` / `[184.369,285.969]` | Exact (`0.0 mm³`) |
| `Back Stretcher` | `b_back_str` | `PartDesign::Body` | — | White Oak | 22 | 10,383,499.7 | `[-13.877,1897.472]` / `[546.100,609.600]` / `[184.369,285.969]` | Exact (`+0.1 mm³`) |
| `Tusk Wedge FL` | `b_wedge_fl` | Master `PartDesign::Body` | `Tusk Wedges` | Black Walnut | 9 | 91,994.0 | `[83.538,173.277]` / `[25.400,34.925]` / `[136.473,361.799]` | Exact (`0.0 mm³`) |
| `Tusk Wedge BL` | `b_wedge_bl` | Live `App::Link` of `b_wedge_fl` | `Tusk Wedges` | Black Walnut | 9 | 91,994.0 | `[83.538,173.277]` / `[574.675,584.200]` / `[136.473,361.799]` | Exact (`0.0 mm³`) |
| `Tusk Wedge BR` | `b_wedge_br` | Live 180° `App::Link` of `b_wedge_fl` | `Tusk Wedges` | Black Walnut | 9 | 91,994.0 | `[1710.318,1800.057]` / `[574.675,584.200]` / `[136.473,361.799]` | Exact (`0.0 mm³`) |
| `Tusk Wedge FR` | `b_wedge_fr` | Live 180° `App::Link` of `b_wedge_bl` | `Tusk Wedges` | Black Walnut | 9 | 91,994.0 | `[1710.318,1800.057]` / `[25.400,34.925]` / `[136.473,361.799]` | Exact (`0.0 mm³`) |
| `Vise Backer` | `b_backer` | `PartDesign::Body` | — | Hard Maple | 25 | 7,148,665.5 | `[315.346,537.596]` / `[0.000,69.850]` / `[266.919,844.070]` | Exact (`0.0 mm³`) |
| `Vise Chop` | `b_chop` | `PartDesign::Body` | `Leg Vise` | Hard Maple | 17 | 9,423,020.9 | `[321.696,524.896]` / `[-63.500,457.200]` / `[184.369,914.400]` | `0.0001%` (`-12.4 mm³`, exact 3-pt bevel normal vs 4-dp rounded ref) |
| `Vise Screw` | `b_screw` | `PartDesign::Body` | `Leg Vise` | Black Walnut | 11 | 1,799,574.2 | `[382.052,464.540]` / `[-177.800,406.400]` / `[638.175,733.425]` | Unthreaded shaft (`+181,633 mm³`; see Approximation 1) |
| `Vise Handle` | `b_handle` | `PartDesign::Body` | `Leg Vise` | Black Walnut | 10 | 369,688.0 | `[370.446,612.702]` / `[-136.783,-104.517]` / `[373.873,761.206]` | Exact (`0.0 mm³`) |

## Native Napkin Features Exercised
- **Direct face & region modeling**: `rect`, `circle`, `polygon` (6-sided hex hub, 8-sided handle), `new_board` (both rectangular and polygonal `region` profiles on vertical and 15°-splayed planes), `push_pull` (Pads for tenons and guide bar; blind and `ThroughAll` Pockets for mortises, bridle slots, half-blind dovetail socket, and tool tray trough).
- **Dress-ups & holes**: `fillet` (`7/16"` and `10.04 mm` rounded corners on `Tusk Wedge FL`), asymmetric `chamfer` (`kind="distances"`, `31.75 × 41.048 mm` top front bevel on `Vise Chop`), and `hole` (`PartDesign::Hole` for `2.25"` vise screw bores in `Vise Backer` and `Vise Chop`, plus the `30°` `35.0 mm` handle bore drilled directly on the perpendicular hex flat of `Vise Screw`).
- **Live relationships (G04)**: `rotate` (`copy=True`, 180° around `(941.7975, 304.8, 0)`), `move` (`copy=True`), and `mirror` (`Part::Mirroring`). All 4 splayed legs share one master definition (`b_leg_fl`), each pair of short stretchers shares one master, and all 4 tusk wedges share one master (`b_wedge_fl`).
- **Organization & materials**: `make_assembly`, `rename`, `set_material` (`hard-maple`, `white-oak`, `black-walnut`), and `set_units("in-frac:1/16")`.

## Approximations, Missing Features, Workarounds & Blockers

1. **Approximation — Unthreaded `Vise Screw` shaft (missing helical thread-cutting op)**
   - **What is missing**: Napkin has no 3D helix curve or `PartDesign::SubtractiveHelix` / thread-cutting operation (`worker/op_contracts.py` supports planar `sweep` along `line`/`arc`/`curve` drawings and `hole` with `ThreadType=None`; modeled threads are tracked separately in `probes/H409-thread-preview`).
   - **Reproducible step**: Inspect `worker/op_contracts.py` (`collect_contracts()`) or attempt to define a helical V-thread (`pitch=12.7 mm`, `depth=6.35 mm`) on `b_screw`; no Napkin op constructs a helical spine or subtractive helix.
   - **Workaround**: Modeled `Vise Screw` with the exact `2.25"` (`57.15 mm`) major-diameter × `18.5"` (`469.9 mm`) cylindrical shaft, exact `3.75"` × `4.5"` hex hub, and exact `30°` (`35.0 mm`) handle through-bore, omitting the 2-TPI helical thread grooves (`+181,633.3 mm³`, 11 faces vs 140 faces).

2. **Workaround — Enclosed / oblique pockets and compound-angle bevels via `solid` (`PartDesign::Boolean`)**
   - **What is missing**: Napkin's `rect`/`push_pull` sketches always attach directly to an existing planar face and extrude/pocket perpendicular to that face; there is no interior offset-plane sketch (e.g. `AttachmentOffset` into the middle of a board), no oblique-direction pocket, and no 3-point datum-plane cut op.
   - **Reproducible step**:
     - On `Leg FL`, cutting the enclosed horizontal long-stretcher mortise (`Y=[15.875..44.450]`, `Z=[184.369..285.969]`) from front face `Y=0` removes the `0.625"` front cheek, while pocketing from the `15°` outer splayed face tilts the mortise walls `15°` off horizontal.
     - On `Front Stretcher` and `Back Stretcher`, the `3/8"` tusk-wedge mortises sit enclosed inside the `1.125"` tenon with non-parallel walls (`15°` inner, `10.462°` outer).
     - On `Vise Chop`, the two upper-front triangular corner bevels lie on compound-angle planes (`n = (±0.7753, -0.6202, 0.1193)`) not parallel to any existing face.
     - On `Vise Backer`, the top tenon's left edge slopes at `~22.5°`, preventing a straight vertical pad from the top face alone.
   - **Workaround**: Built temporary cutter/tenon boards with Napkin `rect`/`new_board` and applied Napkin's native `solid` (`subtract` / `union`) op (`10` `PartDesign::Boolean` features total, `Refine=True`, tool bodies retained hidden and editable). Every resulting part remains a single clean valid `PartDesign::Body` matching the reference face count and volume.

3. **Missing feature — Model-wide parametric `VarSet` / cross-body expression authoring**
   - **What is missing**: Unlike the native FreeCAD reference (`App::VarSet` `Parameters` + `MasterSideSkeleton`/`MasterEndSkeleton` driven constraints), Napkin has no op to create a `VarSet` or author cross-body parametric expressions (`property_edit` edits single-board feature properties).
   - **Reproducible step**: Attempt to change a single global `LegSplayAngle` or `BenchLength` parameter inside Napkin — live mirror/link propagation works across all repeated parts (verified below by drilling `Leg FL` and observing all 4 legs update), but changing bench length or splay angle across non-linked parts requires editing each affected board or re-running `probes/moravian-napkin/build.py`.

4. **Documentation drift — Obsolete `.napkin.json` note in `README.txt`**
   - `README.txt` still states *"Models autosave as .FCStd with an adjacent .napkin.json journal"*, whereas `worker/session.py:609-612` enforces A44 (embedded `NapkinJournal` inside `.FCStd` and refusal to open if `<model>.napkin.json` is present).

## Verification Evidence

### 1. Build, Geometry, Bounds & Collision Check (`probes/moravian-napkin/build.py`)
- Executed via `python3 tools/job.py run -- python3 tools/freecad_probe.py probes/moravian-napkin/build.py`:
  - `109/109` Napkin ops contract-validated and applied with status `ok`.
  - `22/22` visible boards are valid single solids (`len(sh.Solids) == 1`, `sh.isValid() == True`).
  - **Zero collisions**: `0 / 231` pairwise solid intersections `> 1.0 mm³`.
  - **Clean-copy Session reopen + edit + undo**:
    - Copied `04_Napkin_Drawings/moravian-workbench-napkin.FCStd` into a fresh temp directory with no scratch dependencies.
    - Opened via `Session(clean_copy)`: `22` boards, `109` ops, `units=in-frac:1/16`.
    - Applied `+1"` (`25.4 mm`) `push_pull` to `Top`: volume delta `+802,966.1 mm³` (expected `802,966.1 mm³`); undid back to exact original volume (`< 1.0 mm³` diff).
    - Drilled a `3/4"` (`19.05 mm`) through-hole in `Leg FL`: confirmed live volume reduction (`> 20,000 mm³`) on **all four legs** (`Leg FL`, `Leg BL`, `Leg FR`, `Leg BR`), then undid cleanly back to exact original volumes.

### 2. FreeCAD Clean Reopen & Recomputation Check
- Reopened `04_Napkin_Drawings/moravian-workbench-napkin.FCStd` directly in `freecadcmd` (`-u`/`-s` isolated config):
  - `objects=338, recompute=0, errors=0, touched=0`
  - Meta keys present: `['NapkinContentSha256', 'NapkinJournal', 'NapkinModelSha256', 'NapkinRev', 'NapkinUnits']` (`NapkinRev=1`, `NapkinUnits=in-frac:1/16`)
  - Object tree: `23 PartDesign::Body` (`13` primary + `10` hidden consumed boolean tools), `30 PartDesign::Pad`, `6 PartDesign::Pocket`, `3 PartDesign::Hole`, `2 PartDesign::Fillet`, `1 PartDesign::Chamfer`, `10 PartDesign::Boolean`, `2 Part::Mirroring`, `22 App::Link`, `39 Sketcher::SketchObject`, `8 App::DocumentObjectGroup`.

### 3. Real Napkin Viewport + Worker Reopen, Edit, Undo & Visual Inspection (`probes/moravian-napkin/capture_preview.gd`)
- Launched Godot `4.6.1` (`--path viewport --resolution 1280x800 --script ../probes/moravian-napkin/capture_preview.gd -- --heavytest --model=<clean-copy>`) against a clean temporary copy of `04_Napkin_Drawings/moravian-workbench-napkin.FCStd`:
  - `NAPKIN_VERIFY opened: boards=22 ops=109 units=in-frac:1/16 status=✓ FreeCAD confirmed  (round trip 613 ms)`
  - `NAPKIN_VERIFY after_edit: confirmed=true ops=110 boards=22 reject=''` (`+1"` `push_pull` on `Top`)
  - `NAPKIN_VERIFY after_undo: confirmed=true ops=109 boards=22 reject=''` (`m.undo()`)
  - Saved and visually inspected `probes/moravian-napkin/preview.png`, confirming wood grain textures, crisp bridle/mortise/dovetail/tusk-wedge joinery, vise chop bevels, hex hub and 30° octagonal handle, and live history rail.

### 4. Reference File Integrity Check
- `04_Napkin_Drawings/moravian-workbench.FCStd` SHA-256 before and after:
  - `47490bc8fff56ef384932ea84a85fb97d7c11fa94f2660882eab9de61280bf24` (unchanged)
- `probes/freecad-models/moravian-workbench/` untouched (`git status` clean for all reference files).

## Reproduction Instructions

1. **Rebuild `04_Napkin_Drawings/moravian-workbench-napkin.FCStd` and run full geometric + reopen/edit/undo verification**:
   ```sh
   python3 tools/freecad_probe.py probes/moravian-napkin/build.py
   ```
2. **Open interactively in Napkin** (or open a clean copy):
   ```sh
   /Applications/Godot.app/Contents/MacOS/Godot --path viewport -- \
     --model="$PWD/04_Napkin_Drawings/moravian-workbench-napkin.FCStd"
   ```
3. **Re-run automated Napkin viewport reopen/edit/undo verification and re-capture `preview.png`** (on a clean temporary copy so the committed model is untouched):
   ```sh
   python3 -c "
   import os, shutil, subprocess, tempfile
   with tempfile.TemporaryDirectory() as td:
       copy = os.path.join(td, 'moravian-copy.FCStd')
       out = os.path.join(td, 'out'); os.makedirs(out)
       shutil.copyfile('04_Napkin_Drawings/moravian-workbench-napkin.FCStd', copy)
       env = dict(os.environ, PREVIEW_PNG=os.path.abspath('probes/moravian-napkin/preview.png'))
       subprocess.run([
           '/Applications/Godot.app/Contents/MacOS/Godot', '--path', 'viewport',
           '--resolution', '1280x800', '--script', '../probes/moravian-napkin/capture_preview.gd',
           '--', '--heavytest', f'--model={copy}', f'--out={out}',
           f'--worker-log={os.path.join(td, \"worker.log\")}',
       ], env=env, check=True)
   "
   ```
