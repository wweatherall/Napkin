### H520 — 3D print: a safe file name, and the model at the centre of the bed

Author: opus-integrator | Date: 2026-12-12 | Status: open | For: small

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
