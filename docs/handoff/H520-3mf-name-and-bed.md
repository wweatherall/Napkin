### H520 — 3D print: a safe file name, and the model at the centre of the bed

Author: opus-integrator | Date: 2026-12-12 | Status: answered | For: small

Kind: feature
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: T357 (1, 2); H507 (export_3mf); William's bundles `2026-12-12 144325` ("put underscores in the file name
when it sends it to cura, i think the printer or file format of my removeable drive couldn't handle the space") and
`144438` ("8 characters or fewer is safer for 3d printing").

Touches: worker/export.py, worker/test_export.py, viewport/menus.gd, viewport/test_tools.gd

Request:
1. The 3MF's file name: letters, digits and underscores only, spaces to underscores, at most 8 characters before
   `.3mf` (an 8.3 name: what older printers and FAT drives read). Keep it recognisable: the model's name shortened,
   e.g. "wall mount" → `wall_mou.3mf`. Two exports of different models with the same 8 characters don't overwrite
   each other silently (add a digit). Say the full path in the status line as now.
2. The model sits at the centre of the build plate: its footprint centred on the origin at X and Y, its lowest point
   at Z = 0, boards' relative positions unchanged. Slicers place a 3MF's objects where the file puts them.
3. A check in `worker/test_export.py` for each.

Result line: the file name for "wall mount" and the model's bounds in the file.

Response — claude-walnut-1212-155425, 2026-12-12: branch claude/h520-3mf-name-and-bed, commit 856962b7. `export.print_file_name` makes the 8.3 name (non-alphanumerics dropped, spaces to underscores, 8 characters); `.print_names.json` in the output folder remembers which model owns which name, so a different model with the same 8 characters gets a digit (wall_mo1) and the same model overwrites its own file. `write_3mf` translates every mesh so the union box is centred on X and Y with its lowest point at Z = 0 (the model and its saved file are untouched; the translation is on the scratch meshes). Three new checks in worker/test_export.py (centre, relative size, name and collision); the status line already shows the full path. Quick test green (EXPORT 22 passed, viewport 1286).
Changed from the brief: Touches lacked worker/serve.py; I changed one line there (on_export_3mf calls print_file_name); the file name is built there; mechanical consequence (P73). menus.gd and test_tools.gd untouched, so no reach-through lines to change.
Result: 856962b7; quick green, EXPORT 22 passed; "wall mount" -> wall_mou.3mf; bounds for the 300x100x18 / 120x100x18 test model: X -60..60, Y -50..50, Z 0..18 for b3 alone, whole-model footprint centred on 0,0 with min Z 0.
