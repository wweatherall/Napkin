# H841 — Old-file audit, `Array example.FCStd` conversion, and stamping check

## Audit of all 41 `.FCStd` files (`04_Napkin_Drawings/`, `models/`, `examples/`, `~/Documents/Napkin/`)

Tested on read-only copies against `main` (`2ee071cf`) and against H841 after stamping with `tools/stamp_format.py`:

- **10 Napkin models that open today** (all created Dec 6–20, 2026) — all 10 match `main` identically (board IDs, solid volumes to 0.001 mm³, step count, `undo_floor`, `external`) after `tools/stamp_format.py`:
  1. `04_Napkin_Drawings/5 panel/.napkin/5 panel.FCStd` — 17 boards, 22 steps, floor 0, `external=False`
  2. `04_Napkin_Drawings/moravian-workbench-napkin.FCStd` — 22 boards, 109 steps, floor 0, `external=False`
  3. `04_Napkin_Drawings/wall mount.FCStd` — 1 board, 53 steps, floor 53, `external=True` (FreeCAD-edited Dec 12; kept external, FreeCAD changes still noticed identically)
  4. `~/Documents/Napkin/Untitled 3.FCStd` — 3 boards, 34 steps, floor 0, `external=False`
  5. `~/Documents/Napkin/Untitled 4.FCStd` — 7 boards, 32 steps, floor 0, `external=False`
  6. `04_Napkin_Drawings/Untitled.FCStd` — 6 boards, 24 steps, floor 0, `external=False`
  7. `04_Napkin_Drawings/morror array holes.FCStd` — 14 boards, 14 steps, floor 0, `external=False`
  8. `models/model.FCStd` — 7 boards, 77 steps, floor 0, `external=False`
  9. `examples/holed_panel.FCStd` — 1 board, 66 steps, floor 0, `external=False` (already stamped on this branch)
  10. `~/Documents/Napkin/Untitled 2.FCStd` — 1 board, 2 steps, floor 0, `external=False`
- **24 plain FreeCAD files** (no Napkin Meta) — all 24 open unchanged on H841 and are refused by `tools/stamp_format.py`.
- **7 old-layout / backup files** — already refused on `main`, refused on H841 with `This file was saved by an older Napkin and can't be opened here.` (untouched on disk), and refused by `tools/stamp_format.py`:
  - `04_Napkin_Drawings/Array example.FCStd` (pre-PartDesign `App::Part` layout)
  - `04_Napkin_Drawings/old-layout-backup/Array example.FCStd`
  - `04_Napkin_Drawings/old-layout-backup/Old group row.FCStd` (`App::Placement` row)
  - `04_Napkin_Drawings/old-layout-backup/morror array holes.FCStd`
  - `models/model.FCStd.saving.FCStd`
  - `models/old-layout-backup/model.FCStd`
  - `examples/old-layout-backup/holed_panel.FCStd`

## Converted copy of `Array example.FCStd`

`probes/H841-old-files/Array example.FCStd` was converted before removing `worker/update_old_files.py` by replaying all 47 ok ops from `04_Napkin_Drawings/Array example.FCStd` into PartDesign Bodies, verified solid-equivalent across all 14 boards via `_legacy_world_shapes` / `_shapes_equivalent`, and stamped to `NapkinFormat=1`. It opens on H841 with 14 boards, 47 steps, `external=False`. The original `04_Napkin_Drawings/Array example.FCStd` is untouched.
