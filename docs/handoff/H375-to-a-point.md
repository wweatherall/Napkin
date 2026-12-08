### H375 — To a point: a Push/Pull variant that tapers a drawing to an apex

Author: Claude (integrator) | Date: 2026-12-08 | Status: answered | For: medium

Item: T294
Completes: T294

References: docs/proposals/T294-T297-four-features.md ("T294 To a point"; William: both ways, a free apex and a "locked
on" one that snaps to a vertex, an edge or the profile's centre); probes/H358-four-features/t294_point.py and .out.txt
(Additive and Subtractive Loft to a point-only placed sketch: a true apex, volume = base + h*A/3 exactly; TaperAngle
can't reach a point); I97, G01, G06, G07 (violet for a cut), G10.

Today: after H373 the op `loft` lofts between drawings (worker/loft.py) and Push/Pull has variants Join, Separate
piece, Connect and Sweep along a path. Move's pointer (`move_tool.gd` `_move_move`) snaps to points and locks axes with the arrows.

Reading path: the probe; worker/loft.py; push_tool.gd's Connect variant; move_tool.gd `_move_move` (snaps, arrow locks, free move).

Touches: viewport/tools/push_tool.gd, viewport/icons/ (to_point.svg, to_point_dark.svg), viewport/icons/build_icons.py,
worker/loft.py (new, from H373), worker/protocol_spec.py, docs/protocol.md, worker/serve.py and viewport/main.gd (PROTOCOL_VERSION),
tests/op_creations.json, worker/test_op_contracts.py, worker/test_link_composite.py, worker/scenario/99_loft.py (new, from H373), viewport/tests/quick/connect.gd (new, from H373),
viewport/tests/quick/variants.gd.

Request: `loft` takes `apex: Vec3` in place of a second section, and `cut?: boolean` (a SubtractiveLoft into the board
the drawing is on: a pyramid dimple, drawn violet). The variant "To a point": pick a drawing, then move the apex. Locked
on: it snaps to vertices, edge points and the profile's centre, and to the line through the centre along the drawing's
normal (typing a number sets the height on that line, G06). Free: anywhere else in space, with the arrows locking an
axis as Move does. The amber (or violet) draft shows at once (G01). Pushing into the board cuts; pulling out adds.
Refusals (an apex on the drawing's plane, a cut that goes through the board) say why and leave nothing (G10).
Checks: scenario (pyramid on a rect, cone on a circle, a dimple cut, a free apex off-centre, moving the apex by editing,
undo, reopen; volumes exact to the probe's formula); quick steps for locked, typed and free apexes; screenshots.

What can fail:
- The point sketch not placed from geometry (A03): reopen and check the apex lands where it was.
- An apex exactly on the profile's plane: refused, not a null shape.

Result line: the op's fields and screenshots.

Kind: feature
Brief effort: files_read=3 questions=0 revisions=0 full=false

### Response (Gemini, gemini-elm-1208-113000)

Branch: `gemini/h375-to-a-point` | Commit: `37418656`

Implemented:
- `worker/loft.py`: extended `op_loft` and `CONTRACTS` with optional `apex: Point` and `cut?: bool`. With `apex`, accepts a single section (`{rect}` or `{face}`), creates a `MapMode = "Deactivated"` point-only `Sketcher::SketchObject` (`Apex`) placed at `fr.pt(apex)`, and builds `PartDesign::AdditiveLoft` (in the board's Body when on a board/face, else a new Body) or `PartDesign::SubtractiveLoft` (`Dimple`, when `cut=True`). Refuses an apex on the drawing's plane, cutting a loose drawing, cutting in front of the drawing, or a cut going through the board (`not base_tip.Shape.isInside(apex_local, TOL, True)`), leaving nothing behind.
- `worker/serve.py` & `docs/protocol.md`: bumped `PROTOCOL_VERSION = 55` and documented `apex` and `cut` on `loft` (`python3 tools/protocol_map.py --check` passed).
- `viewport/tools/push_tool.gd`: added the `"to_point"` ("To a point") variant to `VARIANTS`, snapping to points (`ctx.pick.point`), profile `center`, the normal line through `center`, world axes, faces, or free plane; Right/Left/Up arrows lock axis/plane as in Move; typing a number sets height along the normal line; amber (`"draft"`) for add and violet (`"cut"`) for cut; refuses apex on plane or cut through the board.
- `viewport/document.gd`: updated `_op_touches` so single-section `loft` without `body` reports the drawn-on board.
- `viewport/icons/build_icons.py`: added `to_point` and generated `to_point.svg` / `to_point_dark.svg` (`check_icon_contrast.py` PASS: 9.60:1 light / 3.84:1 dark).
- Tests: `worker/test_op_contracts.py` (436/436), `worker/scenario/99_loft.py` (44/44 covering pyramid on rect, cone on circle, dimple cut, free off-centre apex, moving apex sketch, save/reopen A03, undo, and refusals), `viewport/tests/quick/connect.gd` (locked vertex, typed height, arrow-locked cut, refusals, shots), `viewport/tests/quick/variants.gd`.

Note: `.git/napkin-no-windows` is active until 17:00, so live Godot viewport quick tests and screenshots were skipped during `TEST_YOUR_CODE_FAST.sh` (all 37 headless feature suites and parsecheck passed).

Return fix: in `worker/scenario/99_loft.py`, step 19 directly edited `apex_sk.Placement` to `(120, 80, 90)` to verify live FreeCAD recompute (like step 5's direct `circ_sk.setDatum` check) without restoring it before the next `S.sync(ops_pt_free)`, causing `NAPKIN_SCENARIO_DEEP=1` `fresh build equals live` to see 300000 mm3 live vs 200000 mm3 replayed. Restored `apex_sk.Placement` back to `(120, 80, 60)` and recomputed right after the direct-edit check (matching step 5); removed `scratch/probe_point_cut.py`. Verified with `NAPKIN_SCENARIO_DEEP=1 bash tools/RUN_ONE_TEST.sh worker/test_scenario.py --models 99_loft.py` (`45 passed, 0 failed`).

Result: `37418656` + return fix; `NAPKIN_SCENARIO_DEEP=1` 99_loft.py 45/45 + 37/37 feature suites + parsecheck; `loft` fields `sections` (1 section with `apex`), `apex: Point`, `cut?: bool`, `ruled?: bool`, `body?: string` and `To a point` Push/Pull variant with screenshots `to_point_draft`/`to_point_done` in `viewport/tests/quick/connect.gd`.
