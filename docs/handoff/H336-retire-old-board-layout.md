### H336 — Retire the old board layout

Author: Claude (integrator) | Date: 2026-12-07 | Status: open | For: large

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
