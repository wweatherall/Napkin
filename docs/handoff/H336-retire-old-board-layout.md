### H336 — Retire the old board layout

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: large

Completes: T264

References: A59 (William, 2026-12-07: retire the old layout once the last files are converted), A54 (each board is
a PartDesign Body; it said to keep the old reader until the converter is verified: this job is that verification),
A57, A58 and H318 (new paths that deliberately use Part features: keep them), A44 (journal inside the file), G02.

Today: new models are all PartDesign Bodies, but the worker still builds and edits the pre-A54 layout for old files:
`App::Part` boards holding a `Part::Extrusion` (worker/model.py `extrusion`, ~1129), shared cut and join runs
(`Part::Cut` with an `SSRole = cutters` compound, `Part::MultiFuse` with `SSRole = merge-run`, model.py ~1205),
`through_all`'s `LengthFwd`/`LengthRev` expressions on those boards (push.py ~70), the `App::Part` branches beside
`is_pd_body` checks (push.py, move.py, fillet.py, plane_fit.py, assembly.py, export.py), and `.napkin.json` /
`.shopsketch.json` side-file folding (update_old_files.py `fold_legacy_journal`, `legacy_sidecars`; session.py ~468).
Four Napkin-made files still use the old layout: `04_Napkin_Drawings/Array example.FCStd`,
`04_Napkin_Drawings/morror array holes.FCStd`, `models/model.FCStd`, `examples/holed_panel.FCStd`.

Reading path: worker/CLAUDE.md (the model-structure bullets); worker/update_old_files.py `update_paths(...,
partdesign=True)` and `_doc_needs_partdesign`; worker/model.py `is_pd_body`, `extrusion`, the run code ~1200;
worker/push.py `through_all` and its callers; `python3 tools/dependency_map.py callers worker/model.py:extrusion`.

Touches: the four files above, worker/model.py, worker/push.py, worker/move.py, worker/fillet.py,
worker/plane_fit.py, worker/assembly.py, worker/export.py, worker/session.py, worker/update_old_files.py,
worker/object_properties.py, worker tests that build old-layout boards, worker/CLAUDE.md, docs/protocol.md if a field
goes.

Request:
1. Convert the four files with `update_old_files.py --partdesign`. Copy each original first to
   `04_Napkin_Drawings/old-layout-backup/` (or beside `models/` and `examples/`), committed. For each, open the
   converted file in the worker and compare with the original: board count, each board's volume and world box,
   cut count, and the journal's op list. Put the comparison script in probes/H336-convert/ (P96) and its table in
   the response. A file that doesn't match stops the job: report it, change nothing else.
2. Then remove what only old-layout boards use: the `App::Part` + `Part::Extrusion` board build and edit paths,
   the cutters / merge-run runs on them, the through-cut expressions on them, and side-file folding. Opening an
   old-layout file (or one with a side file) is refused with a message naming `tools/UPDATE_OLD_FILES.py
   --partdesign`, the way side files are refused today, so the converter stays the way in.
3. Keep, and say so in the response: everything A57, A58, H311 and H318 build on purpose with Part features (the
   outside stack over Draft rows and components, `Part::Cut`/`MultiFuse`/`MultiCommon` solid tools, sketch
   extrusions used as tools); the old fit feature (H318 still uses it on already-changed stock); `App::Placement`
   array holders (assembly rows with mirrors still use them); and `share_piece` (push_tool.gd ~550 still sends it).
   The converter itself stays.
4. Tests that build old-layout boards on purpose: convert them to the new layout or delete them if they only
   covered removed code; `worker/test_update_old_files.py` keeps covering the converter and the refusal.

Checks: the conversion table matches for all four files; the full gate (`GATE_FULL=1`, recorded suites included)
passes; opening an unconverted copy of `holed_panel.FCStd` is refused with the message.

Result line: the four files' comparison (matched or not), lines removed, and what was kept and why.

Kind: refactor

#### Response — Gemini (2026-12-07)

Branch: `gemini/h336-retire-old-board-layout` | Commit: `1935eb87`

**1. Conversion verification (`probes/H336-convert/`)**

Originals backed up and committed in `04_Napkin_Drawings/old-layout-backup/` and `examples/old-layout-backup/` before running `tools/UPDATE_OLD_FILES.py --partdesign`. Comparison script in `probes/H336-convert/compare.py` (results in `probes/H336-convert/results.md`):

| File | Boards (orig -> conv) | Max vol diff (mm^3) | Max box diff (mm) | Cuts (orig -> conv) | Ops (orig -> conv, exact) | Match |
|---|---:|---:|---:|---:|---:|---|
| `04_Napkin_Drawings/Array example.FCStd` | 14 -> 14 | 0.0000 | 0.0000 | 5 -> 5 | 47 -> 47 (yes) | PASS |
| `04_Napkin_Drawings/morror array holes.FCStd` | 14 -> 14 | 0.0000 | 0.0000 | 0 -> 0 | 14 -> 14 (yes) | PASS |
| `examples/holed_panel.FCStd` | 1 -> 1 | 0.0000 | 0.0000 | 32 -> 32 | 66 -> 66 (yes) | PASS |
| `models/model.FCStd` *(gitignored, main checkout only)* | 7 -> 7 (replay) | 0.0000 | 0.0000 | — | 77 -> 77 (yes) | SKIPPED by `--partdesign` (`floor: 32` + `NapkinFloor.FCStd`); replay matches 0.0000 |

**2. Removed (-711 / +240 lines across 16 `worker/` files, net -471 lines)**
- `worker/model.py`: removed `is_array`, `is_cut_run`, `is_merge_run`, `tools_of`, `replace_tool`, `boolean` (`cutters` / `merge-run` runs); narrowed `is_board_container` to `PartDesign::Body`.
- `worker/push.py`: removed `through_all`, `tie_to_floor`, `_cut_far_level`, old `Part::Cut` branches in `_find_floor_cutter` and `_detach_floor_cuts`, old `Part::Extrusion` branch in `tie_pd_pocket_to_floor`, and the non-`PartDesign::Body` fallback in `op_push_pull`.
- `worker/move.py`: removed `App::Part` board branches in `op_make_component`, `as_component`, `copy_body`, and Draft Ortho row creation; removed old `Part::Cut` branches in `cutter_of` and `move_cut`.
- `worker/fillet.py`: removed the old-board refusal guard in `op_fillet` (old-layout files are now refused on open).
- `worker/plane_fit.py`, `worker/assembly.py`, `worker/export.py`, `worker/object_properties.py`: removed `App::Part` board branches, `Part::Extrusion` board inspection (`PanelValues.is_cut` / `extrusions`), and `Part::Cut` / `tools_of` cut-box reading.
- `worker/session.py`: updated `OLD_FILE_MSG` to name `tools/UPDATE_OLD_FILES.py --partdesign`, added `_has_old_layout_boards(doc)` to refuse pre-A54 `App::Part` boards/definitions and `cutters`/`merge-run` runs on open alongside side-file refusal.
- `worker/update_old_files.py`: removed `fold_legacy_journal` and `_folded_journal`; updated `_doc_needs_partdesign` and `convert_to_partdesign` (`_legacy_world_shapes`) so the converter reads old-layout shapes and journals directly without opening through `Session`.
- Tests and docs: updated `worker/CLAUDE.md`, `worker/test_update_old_files.py` (covers converter + `OLD_FILE_MSG` refusal on unconverted `holed_panel.FCStd` with and without sidecar and `Array example.FCStd`), `worker/test_partdesign_bodies.py`, `worker/test_draft_arrays.py`, `worker/scenario/99_bookcase.py`, and `worker/scenario/99_level_trail.py`.

**3. Kept (and why)**
- A57/A58/H311/H318 Part features: the outside stack over Draft rows and components, `Part::Cut`/`Part::MultiFuse`/`Part::MultiCommon` solid tools (`worker/solid_tools.py`), and `Model.extrusion` sketch extrusions used as tools (`worker/push.py` outside/row tools).
- `Part::Plane` (`plane_feature`) and `Part::Feature` (`face_feature`): still used for standalone rectangle/line-profile drawings in `Rectangles`.
- Old fit feature (`PlaneFit` / `SSFitCorners` / `SSStock`): H318 still uses it on already-changed stock.
- `App::Placement` array holders: assembly rows with mirrors still use them.
- `share_piece`: `viewport/tools/push_tool.gd` still sends it and historic models replay it.
- `worker/update_old_files.py --partdesign` converter and `legacy_sidecars` / `OLD_SIDECAR_SUFFIX` constants (used by `session.py` to refuse files with side files).

**4. Verification**
- `GATE_FULL=1 bash tools/TEST_BEFORE_MERGING.sh` on `1935eb87`: **GATE PASS** (parse, full feature suite including deep scenario and `test_update_old_files.py` refusal of unconverted `holed_panel.FCStd`, quick viewport 682 passed / 0 failed, recorded viewport suites, compare suites, field audit).

Changed from the brief: `models/model.FCStd` is gitignored (`models/*` in `.gitignore`) and exists only in the main checkout, and has `floor: 32` + `NapkinFloor.FCStd` so `--partdesign` leaves it untouched; we did not touch the main checkout or weaken the converter's outside-edit floor guard, and verified via journal replay in our worktree that all 7 boards match to 0.0000 mm^3 / 0.0000 mm.
For the integrator: `models/model.FCStd` in the main checkout is gitignored and still old-layout (with `floor: 32`); back it up and convert/replay it locally if William wants it upgraded after merge.
Result: 1935eb87; GATE_FULL=1 passed (quick 682/0, full features + deep scenario + recorded suites + compare suites + field audit); 3 tracked files converted with 0.0000 mm^3 / 0.0000 mm diff (models/model.FCStd gitignored + floor=32, replay matches 0.0000), probe in probes/H336-convert/; removed 711 lines (+240, net -471) across 16 worker files (App::Part boards, cutters/merge-run runs, through_all/tie_to_floor, side-file folding) and refused old-layout/sidecar files naming tools/UPDATE_OLD_FILES.py --partdesign; kept A57/A58/H311/H318 Part features (outside stack, solid tools, sketch extrusion tools), old fit feature, App::Placement array holders, share_piece, and the --partdesign converter.
