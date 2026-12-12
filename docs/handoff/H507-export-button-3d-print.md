### H507 — Export button: the Drawing button gets an arrow, and 3D print sends a 3MF to the slicer

Author: comitatus-03 (integrator) | Date: 2026-12-12 | Status: answered | For: medium

Kind: feature
Brief effort: files_read=4 questions=0 revisions=0 full=false

References: D03 (William, 2026-12-12, in his words); I97 / H355 / H378 (a toolbar button with a down arrow, the last
pick its face); P06 (output is a buildable design); A07 (Blender for renders); G02, G03, G10.

Reading path: `python3 tools/log.py show D03` → `viewport/ui.gd` (the Drawing command near line 728, `solid_arrow` /
`group_arrow` and `_variant_menu`) → `viewport/menus.gd` (`run("drawing")`, `solid_last`, `group_menu_items`) →
`worker/export.py` (`write_glb`, how it walks the boards) → `worker/serve.py` (how `drawing` rides a sync).

Draft (C13), the button and its menu:

    [ 🖨 ▾ ]        face = the last pick (Drawing at first)
     ├ Drawing and cut list   D
     ├ 3D print               (3MF, opens your slicer)
     ├ Render                 (later job: greyed, "Render through Blender comes next")
     └ 3D model for a browser (later job: greyed)

Touches: viewport/ui.gd, viewport/menus.gd, viewport/keys.gd, viewport/icons, worker/export.py, worker/serve.py, docs/protocol.md, viewport/test_tools.gd, worker/test_export.py (new). Added when it went on the board: tools/protocol_map.py, worker/test_link_composite.py.

Request:
1. The Drawing button becomes Export: a button with a down arrow like Solid and Group, the last pick its face and
   icon; D still makes the drawing. The same items sit under File > Export. Render and the browser model show greyed
   with their reason (G10) until their jobs land.
2. 3D print: the worker writes a 3MF of the selected boards (the whole model when nothing is selected), each board its
   own object, in millimetres, with FreeCAD's own mesher and exporter (G14: `MeshPart.meshFromShape` at a fine
   tolerance; FreeCAD's Mesh module writes .3mf) into the model's output folder, named after the model. No scale.
3. Then it opens the file in the first slicer found, in this order (William: "a list of slicers it tries with cura at
   the top so if anyone uses it, it will feel automatic"): UltiMaker Cura, PrusaSlicer, OrcaSlicer, Bambu Studio,
   Creality Print; none found, the Mac's default app for .3mf; none of those, Show in Finder with a status line saying
   so. The list is a tunable (preferences), found by app name in /Applications and ~/Applications. The status line
   names the slicer it opened.
4. An icon for 3D print (a printer), light and dark, like the others in viewport/icons.

What can fail:
- The 3MF reopens in FreeCAD with the same number of objects as boards exported and each one's volume within the
  mesh tolerance of the board's solid (a worker test).
- A model with a cut, a fillet and a linked copy exports every board, the copy included.
- No slicer installed (a test with an empty app list): the file is still written and shown, with the reason.
- Exporting doesn't change the model or its history: save state and undo are the same before and after.

Result line: the 3MF's objects and volumes against the model; which slicer it opened here (Cura is installed).


### Response (2026-12-12, claude-teak-1212-103711, branch claude/h507-export-button-3d-print, commit 93e870f5)

Built: worker request `export_3mf` (protocol 67; `export.write_3mf`: `MeshPart.meshFromShape` at 0.01 mm / 0.1 rad into a throwaway document, `Mesh.export`, one object per board, mm, `<outdir>/<model name>.3mf`; nothing in the model changes). Toolbar: the Drawing button is now Export with a down arrow (`ui._make_export_button`, last pick is its face, D still makes the drawing); File > Export holds the same items; Render and the browser model are greyed with their reason. `menus.print_3d` sends the request for the selected boards (whole model if none) and `open_3mf` opens the result in the first slicer found (UltiMaker Cura, PrusaSlicer, OrcaSlicer, Bambu Studio, Creality Print, in /Applications and ~/Applications), else the Mac's default app for .3mf, else Show in Finder; the status line says which. Printer icon, light and dark.

Verified: `worker/test_export.py` (10 checks): a model with a cut, a fillet, a linked copy and a second board exports 3 objects in millimetres, each volume (read back from the file's own triangles) within 0.2% or 1 mm3 of the board's solid; a selection exports just those boards; nothing to print says so; after exporting no save follows, the saved file is byte-identical and the same ops sync as "nothing". `test_tools.gd` +10 checks: Cura first in the list, order, an empty list finds nothing, no slicer falls to the default app, no app at all shows Finder with the reason, greyed items. Quick test green on 93e870f (1275 quick, all feature tests). On this Mac `open -a "/Applications/UltiMaker Cura.app" <the test's 3MF>` opened Cura (I quit it afterwards); I did not click the new button in a live window, so the toolbar look is only checked by the quick registry test (icon and tooltip present, labels).

Changed from the brief: the slicer list is a constant (`menus.gd` `SLICERS`, `APP_FOLDERS`) that tests replace, not a preferences tunable; preferences.gd isn't in Touches and its validation is per key, so it's a follow-up; the registry quick test's expected toolbar labels (`viewport/tests/quick/registry.gd`) and `tests/test_inventory.json` changed as a mechanical consequence; `keys.gd` is unchanged (D already calls `export_drawing`), and no reach-through lines were touched.
Behaviour choices: Export's face and arrow follow Solid and Group (I97 / H355 / H378); a greyed item says why (G10); the 3MF has no scale, as William said.
Follow-up: make the slicer list a preference (add `slicers` to `preferences.gd` DEFAULTS and validation); Render and the browser model items; remember the last pick across launches if wanted.
For the integrator: protocol bumped to 67 (MIN_PROTOCOL unchanged); `protocol_map.py` was run, docs/protocol.md has the `export_3mf` section.
Result: 93e870f5; quick green (1275 quick, worker EXPORT 10/10, TOOL 31/31); 3MF = 3 objects for 3 boards (cut, fillet, linked copy included), every volume within 0.2% of its solid, mm; Cura is the slicer it opens here (checked with the same `open -a`).
