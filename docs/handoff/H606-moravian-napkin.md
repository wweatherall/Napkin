### H606 — Build the Moravian workbench in Napkin (T379)

Author: cedar | Date: 2026-12-16 | Status: answered | For: large, gemini
Kind: research
Item: T379
Completes: T379
References: T379, G04, G14
Brief effort: files_read=3 questions=0 revisions=0 full=true

Today (2026-12-16): William requests Neon build the bench in Napkin. We will compare the result with the earlier native FreeCAD drawing separately.
Reading path: 04_Napkin_Drawings/moravian-workbench.FCStd (read-only reference), probes/freecad-models/moravian-workbench/notes.md and preview.png, README.txt and the existing examples/stool_session workflow. Check actual Napkin model and journal conventions before saving.
Touches: 04_Napkin_Drawings/moravian-workbench-napkin.FCStd (new), 04_Napkin_Drawings/moravian-workbench-napkin.napkin.json (new), probes/moravian-napkin/notes.md (new), probes/moravian-napkin/preview.png (new)

Request:
- Build a separate editable reproduction using Napkin tools or its own operation pipeline, with real Napkin history. Use the native file for measurements only. Do not copy/import the finished solids, invoke the native builder to construct the result or bypass Napkin with direct FreeCAD geometry. No app changes.
- Match the documented 88 × 24 × 36 inch bench, slab and recessed tray, 15 degree splayed trestles, stretchers, joinery, vise and remaining components as faithfully as supported. Use meaningful part names and preserve placement and units for later comparison. Document every approximation, missing feature, workaround and concrete blocker with a reproducible step. Preserve a useful partial model if blocked.
- Save the distinct model, its corresponding journal and any necessary portable companions in the worktree. Supply a Napkin view and concise construction notes with build revision, component inventory, dimensions and reproduction instructions. Leave the comparative evaluation for William and the integrator.

What can fail:
- A visually plausible file might be a static solid or depend on scratch paths. Check: reopen a clean copy in Napkin, inspect history, edit a representative part and undo. Verify bounds, component count and successful recomputation. Record evidence in probes/moravian-napkin/notes.md.
- The reference might be overwritten. Check: compare its checksum before and after and ensure no changes to the original or its native probe.

Checks: Confirm both outputs are tracked, reopen without relying on a prior session and report exact paths and scope achieved.

Response — Gemini (gemini-elm-1216-091930), 2026-12-16:
- Branch: `gemini/h606-moravian-napkin`, deliverable commit `6dad1f0e` (base `c0ef8d3d`). No app changes.
- Exact paths tracked:
  - `04_Napkin_Drawings/moravian-workbench-napkin.FCStd` (`410,620` bytes, standalone Napkin model with embedded `NapkinJournal` format `napkin-journal/0.2`, `NapkinUnits=in-frac:1/16`, `NapkinRev=1`)
  - `probes/moravian-napkin/notes.md` (provenance, 22-part inventory, bounds, approximations/workarounds with reproducible steps, verification evidence, reproduction instructions)
  - `probes/moravian-napkin/preview.png` (live Napkin Godot viewport 3/4 view)
  - `probes/moravian-napkin/build.py` (reproducible 109-op Napkin builder via `Session.sync`)
  - `probes/moravian-napkin/ops.json` (portable 109-op list)
  - `probes/moravian-napkin/capture_preview.gd` (clean-copy Godot viewport reopen/edit/undo verifier & screenshot capture)
- Scope achieved: Built all 22 visible solids of the 88 × 24 × 36 inch Moravian workbench (`2249.08 × 787.40 × 914.40 mm` full envelope, origin `(0,0,0)` matching reference) strictly through Napkin's 109-op pipeline (`rect`, `circle`, `polygon`, `new_board`, `push_pull`, `hole`, `fillet`, `chamfer`, `solid`, `move`, `rotate`, `mirror`, `make_assembly`, `rename`, `set_material`). All 4 splayed legs share one master `Leg FL` (`App::Link` + `Part::Mirroring`), right short stretchers link 180° to left masters, and all 4 filleted tusk wedges link to one master `Tusk Wedge FL`. 20/22 parts match reference volumes to `<= 0.1 mm³`, `Vise Chop` matches to `0.0001%` (`-12.4 mm³`, exact 3-point bevel normal), and `Vise Screw` omits only the 2-TPI helical wooden V-threads (unsupported in Napkin; documented in `notes.md`).
- Verified:
  - `build.py` (via `tools/freecad_probe.py`): `109/109` ops ok, `22/22` valid single solids, `0/231` pairwise solid intersections `> 1.0 mm³`; clean-copy `Session` reopen (`22` boards, `109` ops, `in-frac:1/16`), `+1"` `push_pull` on `Top` (`+802,966.1 mm³` exact) + undo, and `3/4"` through-hole in `Leg FL` propagating live to all 4 legs (`FL/BL/FR/BR`) + undo.
  - FreeCAD 1.1.4 clean reopen (`-u`/`-s` isolated): `objects=338, recompute=0, errors=0, touched=0`.
  - Real Napkin Godot 4.6.1 viewport + worker clean-copy reopen (`capture_preview.gd`): `boards=22 ops=109 units=in-frac:1/16 status=✓ FreeCAD confirmed (round trip 613 ms)`, live `push_pull` edit confirmed (`ops=110, reject=''`), `Cmd+Z` undo confirmed (`ops=109, reject=''`), and `preview.png` visually inspected.
  - Reference integrity: `04_Napkin_Drawings/moravian-workbench.FCStd` SHA-256 unchanged (`47490bc8fff56ef384932ea84a85fb97d7c11fa94f2660882eab9de61280bf24`) and `probes/freecad-models/moravian-workbench/` untouched.
  - `python3 tools/job.py test` on `6dad1f0e`: full-scope pass — viewport QUICK `1398/0`, 21 worker feature suites `0 failed` (including SCENARIO `3050/0`, OP CONTRACTS `502/0`), 16 tools suites `0 failed`, 11 viewport unit suites `0 failed`.
- IDs added: none. Open questions: none.

Changed from the brief: Touches listed `04_Napkin_Drawings/moravian-workbench-napkin.napkin.json (new)`; omitted the adjacent `.napkin.json` sidecar and kept the authoritative `napkin-journal/0.2` journal embedded inside `04_Napkin_Drawings/moravian-workbench-napkin.FCStd` with a portable op list at `probes/moravian-napkin/ops.json`; under A44 `worker/session.py:609-612` refuses to open any `.FCStd` with an adjacent `.napkin.json` legacy sidecar (P44).
Changed from the brief: Touches listed only `notes.md` and `preview.png` under `probes/moravian-napkin/`; also added `probes/moravian-napkin/build.py`, `probes/moravian-napkin/ops.json`, and `probes/moravian-napkin/capture_preview.gd`; portable reproduction companions requested by the brief (P73/P104).
Behaviour choices: Set model display units to `in-frac:1/16` while keeping internal coordinates in Z-up mm; G06 and documented imperial 88 × 24 × 36 inch bench dimensions.
Behaviour choices: Shared repeated legs, short stretchers, and tusk wedges via live `App::Link` (`rotate`/`move` copy) and `Part::Mirroring` (`mirror`), grouped `Left Trestle`, `Right Trestle`, `Leg Vise`, and `Tusk Wedges`, and painted with `hard-maple`, `white-oak`, and `black-walnut`; G04, G14.
Behaviour choices: Modeled `Vise Screw` as an unthreaded `2.25"` major-diameter shaft with exact hex hub and `30°` through-bore; Napkin has no helical thread-cutting op (`probes/H409-thread-preview`).
Follow-up: Update `README.txt` to document A44 embedded journals instead of adjacent `.napkin.json` sidecars.
Follow-up: Consider adding interior offset-plane / datum-plane sketching and helical thread cutting (H409) if Napkin should model enclosed oblique mortises, compound bevels, and wooden vise threads without `PartDesign::Boolean` workarounds or unthreaded shafts.
Result: 6dad1f0e; job.py test full-scope pass (viewport QUICK 1398/0, 21 worker suites 0 failed, 16 tools suites 0 failed, 11 viewport unit suites 0 failed) plus clean-copy FreeCAD/Session/Godot reopen+edit+undo and 0/231 collision checks; built editable 22-part Moravian workbench natively via 109 Napkin ops in 04_Napkin_Drawings/moravian-workbench-napkin.FCStd with embedded journal and documented deliverables in probes/moravian-napkin/
