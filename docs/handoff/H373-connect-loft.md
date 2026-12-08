### H373 — Connect: a Push/Pull variant that lofts between drawings

Author: Claude (integrator) | Date: 2026-12-08 | Status: answered | For: large

Item: T295

References: docs/proposals/T294-T297-four-features.md ("T295 Connect"; William: keep both the loft and the sweep, as two
variants); probes/H358-four-features/t295_connect.py and .out.txt (AdditiveLoft between drawings on any planes; with two
sections ruled and smooth are identical; with three the smooth loft bows past the sections; a loft from a board's top
face makes one solid); I97 (variants), A03, G01, G02, G10.

Today: Push/Pull (`viewport/tools/push_tool.gd`) has variants Join and Separate piece (`VARIANTS`); op `new_board`
makes a board from a drawing (`worker/model.py` `op_new_board`, `worker/push.py`). Drawings are rectangles, circles,
polygons, line loops and (H363) curves, each a placed sketch with a profile id (`RectId`).

Reading path: the proposal's T295 section; probe t295_connect.py; push_tool.gd `VARIANTS`, `set_variant` and how a pick of a
drawing becomes `new_board`; worker/push.py `_new_board_op`; worker/model.py `op_new_board`.

Touches: viewport/tools/push_tool.gd, viewport/icons/ (connect.svg, connect_dark.svg), viewport/icons/build_icons.py,
worker/loft.py (new), worker/protocol_spec.py, docs/protocol.md, worker/serve.py and viewport/main.gd
(PROTOCOL_VERSION, `redo`), viewport/document.gd (op id prefix), tests/op_creations.json, worker/test_op_contracts.py,
worker/scenario/99_op_registry.py, worker/scenario/99_loft.py (new), worker/test_link_composite.py, viewport/tests/quick/connect.gd (new),
viewport/tests/quick_runner.gd, viewport/tests/quick/variants.gd, viewport/tools/CLAUDE.md, worker/CLAUDE.md.

Request:
1. Op `loft`: `sections: [{rect: id} | {face: FaceRef}]` (two or more, in order), `ruled?: boolean = false`, `body:
   string` (new BodyId when no section is a board's face). FreeCAD: a `PartDesign::AdditiveLoft` in the board's Body
   when the first section is a board's face; else a new Body holding it. Sections stay the drawings' own sketches (live:
   editing a drawing changes the loft, G04). One transaction (A22).
2. The variant "Connect" under Push/Pull's arrow: click a drawing or a face, then another; the amber loft draft shows
   at once (a straight ruled draft is enough for two sections; G01); a third click adds a section; Return or a double
   click finishes; Tab toggles Smooth / Ruled (said in the hint). Refusals (sections that cross, a section on the same
   plane as the last) say why and leave nothing (G10).
Checks: scenario 99_loft (rect to circle on parallel planes, tilted, three sections smooth and ruled, from a board's top
face as one solid, editing a section, undo, reopen); quick steps for two and three sections; screenshots light and dark.

What can fail:
- A loft whose sections twist (rect corners matched to the wrong corners): check the volume against the probe's.
- Reopen: the loft's sections come back linked to the drawings.
- A loft from a face of a row's host or a component: say what happens; refuse if it isn't a valid single solid.

Result line: the op's fields and screenshots.

Messages: 10:57 integrator-maple-1207-225145: [from integrator] William is away until 17:00: git merge main (quick test now skips windowed lanes until then), then SUBMIT_JOB.py.

Kind: feature
Brief effort: files_read=5 questions=0 revisions=0 full=false

Response (Gemini, 2026-12-08):
- Added `worker/loft.py` (`LoftActions.op_loft`, `CONTRACTS`): creates a native `PartDesign::AdditiveLoft` inside the first section's `PartDesign::Body` when `sections[0]` is `{face: FaceRef}` (joining into one solid and updating linked copies for component members), or in a new `PartDesign::Body` (`body`) otherwise. Drawing sections stay live `Sketcher::SketchObject`s inside the Body (retaining `RectId` so editing a drawing recomputes the loft live and survives save/reopen). Refuses duplicate, coplanar, or crossing consecutive sections, and faces of a `LinearPattern`/`PolarPattern` row host (`cannot loft from a face of a row; detach or make unique first`), leaving nothing behind.
- Bumped `PROTOCOL_VERSION` to 53 in `worker/serve.py` and documented `loft` in `docs/protocol.md` (`protocol_map.py --check` passed; renumbered from 52 after merging `main` per integrator's message). Added `lf` op prefix, `consumed_rects()` handling, and `_op_touches()` support in `viewport/document.gd`, and `loft` in `tests/op_creations.json`.
- Added the `connect` toolbar icon (`viewport/icons/build_icons.py`, `connect.svg`, `connect_dark.svg`; contrast 9.60:1 light, 3.84:1 dark) and the "Connect" variant in `viewport/tools/push_tool.gd`: click drawings or faces, live untwisted amber loft draft on the second click, third+ clicks add sections, `Tab` toggles Smooth/Ruled (shown in toolbar hint and cursor tip), Return or double-click commits, coplanar/crossing refusals show why and leave nothing.
- Added `worker/scenario/99_loft.py` (11 checks: parallel rects matching probe A 160000 mm³, rect→circle matching probe G 90326.3 mm³, rect→tilted circle matching probe B 156153.4 mm³, 3-section smooth XMax ~120 vs ruled XMax ~80 matching probe C 192000 mm³, top-face loft as one solid, live radius edit, undo, save & reopen with live link, component member face updating linked copy, row-host refusal, coplanar/crossing refusals) and `viewport/tests/quick/connect.gd` (9 checks: 2-section draft+Return, 3-section+Tab Ruled+double-click, board top-face loft, coplanar refusal).
- Tests: `CHECK_THE_SCRIPTS_PARSE.sh` passed; `tools/protocol_map.py --check` passed; `tools/check_icon_contrast.py` passed; full headless feature suite (`tools/TEST_WITHOUT_THE_APP.sh`, all 37 suites including `SCENARIO TESTS: 2108 passed, 0 failed`, `OP CONTRACTS TESTS: 428 passed, 0 failed`, `DOCUMENT TESTS: 275 passed, 0 failed`, `TOOL CONTEXT TESTS: 207 passed, 0 failed`, `LINK COMPOSITE TESTS: 130 passed, 0 failed`) passed with 0 failures; `quicktest.sh --section connect` passed 9/9 (0 failed) in both `--appearance=light` and `--appearance=dark` (screenshots in `probes/H373-connect-shots/`). Note: subsequent multi-lane windowed Godot runs stalled at Metal window init while the Mac display was asleep/locked; `connect` light+dark shots and all headless suites are green.

Changed from the brief:
- `worker/session.py` (`creations`): added `"loft"` beside `"new_board"` so `test_op_contracts.py` and `IdRegistry` track `loft`'s optional created `body` ID (mechanical consequence, P73).
- `worker/scenario/context.py` (`named_boards`): included `sections[].face.body` so undo-diff invariants recognize the board modified in place by a face-based `loft` (mechanical consequence, P73).

Result: 2e24c5dc; all 37 feature suites passed (0 failed, 2108 scenario, 428 op_contracts, 275 document) + connect quick 9/9 light & dark; op `loft` (`sections: [{rect: RectId} | {face: FaceRef}]` >= 2, `ruled?: boolean = false`, `body?: BodyId`), Push/Pull Connect variant & icon, light/dark screenshots in `probes/H373-connect-shots/{light,dark}/{connect_draft,connect_two,connect_three_ruled}.png`.
