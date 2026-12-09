### H393 — Change a fillet or chamfer afterwards: Properties, and clicking a rounded corner again in the tool (T321)

Author: Claude (integrator) | Date: 2026-12-09 | Status: answered | For: large

Item: T321
Completes: T321
Kind: feature
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: William's feedback `2026-12-08 211704` ("I would like to be able to make the corner I'm looking at have a
wider radius"). William, 2026-12-09: the radius editable in Properties, a corner that should differ becoming its own
fillet ("good fix"); and "when you have the fillet or chamfer tool selected, you can click corners again to change the
edge profile". G02 (ordinary editable FreeCAD features), G13 (show what an edit will change before it does).
Today: worker/fillet.py `op_fillet` (~123) makes one PartDesign::Fillet per board for the op's edges; `op_chamfer`
(~248) likewise; viewport/property_panel.gd already lists `Radius` among the paths it edits (~259) as a
`property_edit` op; viewport/tools/fillet_tool.gd (H310, H356, H361) picks edges and sends a new op every time.

Touches: worker/fillet.py, viewport/tools/fillet_tool.gd, viewport/property_panel.gd, worker/scenario/ (one new file),
viewport/tests/quick/fillet.gd

Request:
1. **Properties first**: check whether selecting a filleted board and editing its Fillet's Radius (and a Chamfer's
   Size) in Properties already works end to end. Say what you found. Make it work if it doesn't: the radius change is
   one `property_edit` FreeCAD rebuilds (G02).
2. **One corner different**: in the Fillet or Chamfer tool, clicking an edge that is already rounded (or chamfered)
   picks that existing edge, and the list row says so ("Rounded edge of Board 5, 13 mm"). Typing a new radius and
   Return changes only the picked edges: they move out of their old Fillet into a new one with the new radius (or
   the old Fillet's radius changes if every one of its edges is picked), so the rest keep theirs. Same for Chamfer
   sizes and for switching an edge between Fillet and Chamfer ("change the edge profile").
3. The draft shows the new rounding at once (G01), and the old one is visibly replaced (G13).
4. A radius FreeCAD can't make rejects the op with the reason and leaves the old fillet as it was (G10).

What can fail (P42; the op rewrites existing features): an edge reference that no longer resolves after the split
(name the scenario that checks a split fillet survives save and reopen); undo of the split restores one Fillet with
its old radius; two Fillets on one board in FreeCAD's tree both stay after the board is pushed (T322 is changing the
order of features: coordinate through the integrator if you meet its branch).

FreeCAD first: read how PartDesign::Fillet stores edges and radius; say whether one Fillet per radius or a
variable-radius Part::Fillet fits better, and why.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`; the new scenario (split, save, reopen, undo); quick steps in fillet.gd for
Properties radius edit and for re-picking a rounded edge with a new radius.

Response:
- **FreeCAD first (`probes/H393-fillet-edit/probe.py`)**: `PartDesign::Fillet` stores `Base` (`App::PropertyLinkSub`, `(base_feature, ['EdgeN', ...])`) and a single scalar `Radius` (`App::PropertyQuantityConstraint`); `PartDesign::Chamfer` likewise stores `Base`, `ChamferType`, `Size`/`Size2` (`App::PropertyQuantityConstraint`), `Angle`, and `FlipDirection`. Trying to add a variable-radius `Part::Fillet` into a `PartDesign::Body` is refused by FreeCAD (`ValueError: Body: object is not allowed`). Therefore **one `PartDesign::Fillet` per radius** inside the board's Body is the right native representation: it stays editable inside FreeCAD's linear feature tree and survives subsequent pushes.
- **Properties first**: Editing `PartDesign::Fillet.Radius` and `PartDesign::Chamfer.Size`/`Size2` in Properties did **not** work before this change because FreeCAD types them as `App::PropertyQuantityConstraint`, which was missing from `SCALARS` in `worker/object_properties.py`, so they were reported read-only and `property_edit` rejected them with `This property is read-only`. Also, `PanelValues.board()` only listed `PartDesign::Pad` and `PartDesign::Pocket`, and `viewport/property_panel.gd` didn't list `Size`/`Size2` among top native fields. Fixed all of these: added `App::PropertyQuantityConstraint` to `SCALARS` (typed by quantity unit), added folded `Fillet` and `Chamfer` sections to `PanelValues.board()`, validated `isValid()` after recompute (rejecting impossible radii/sizes with the refusal reason and leaving the old feature intact, G10) and updated `Label` on valid edits, and added `Size`/`Size2` to `viewport/property_panel.gd`.
- **One corner different & switching Fillet/Chamfer (`worker/fillet.py`)**: `op_fillet` and `op_chamfer` match incoming edge geometry refs against existing `PartDesign::Fillet` / `PartDesign::Chamfer` features in the Body. Picking all edges of one feature of the same kind updates it in place; partial picks split the picked edges out of the old feature into a new feature (re-resolving edges shortened by adjacent fillets via midpoint+collinearity, and re-resolving any downstream dressup features by geometry so topological naming cannot drift); switching between Fillet and Chamfer removes emptied features cleanly and adds the new feature; impossible radii reject cleanly leaving the old feature untouched.
- **Live fillet export & viewport re-pick (`worker/export.py`, `worker/session.py`, `worker/serve.py`, `docs/protocol.md`, `viewport/presenter.gd`, `viewport/tool_context.gd`, `viewport/tools/fillet_tool.gd`)**: Exported each board's live `fillets` (feature kind, current radius/size, world pre-fillet edge endpoints, and adjacent face normals/widths) in `bodies.json` (protocol 55 -> 56), stored in `presenter.gd:body_fillets` beside `body_cuts` and exposed via `ctx.model.fillets(id)`. `fillet_tool.gd` now detects clicks on already-rounded or chamfered corners, labels rows `"Rounded edge of Board N, R"` / `"Chamfered edge of Board N, S"`, and replaces the old rounding/bevel at once in the draft (both enlarging and shrinking, G01/G13).
- **Changed from the brief**: Integrator approved scope expansion ("Yes to both. (1) worker/object_properties.py: add PropertyQuantityConstraint to SCALARS, Fillet/Chamfer sections, the invalid-radius rejection and Label update. (2) worker/export.py, worker/serve.py (protocol 55->56), docs/protocol.md (run tools/protocol_map.py), viewport/tool_context.gd, viewport/test_tool_context.gd: yes. viewport/presenter.gd is held by H398 (grid and lines): keep your change there to the few lines that store/expose the exported fillets beside body_cuts..."). Added `worker/object_properties.py`, `worker/export.py`, `worker/session.py` (2 lines wiring `fillets_of` beside `cuts_of`, P73), `worker/serve.py`, `docs/protocol.md`, `viewport/presenter.gd` (minimal lines beside `body_cuts`), `viewport/tool_context.gd`, `viewport/test_tool_context.gd`, and `probes/H393-fillet-edit/probe.py`.
- **Tests**: Added `worker/scenario/99_fillet_edit.py` (Properties Fillet/Chamfer edit & invalid rejection, all-edges in-place update, 4-edge split, `fillets_of` export, undo of split, save & reopen of split fillet, two Fillets surviving `push_pull`, switching Fillet <-> Chamfer) and quick steps in `viewport/tests/quick/fillet.gd` (Properties radius edit 4 -> 6 mm, re-picking a rounded edge and splitting 6 -> 10 mm).

Result: `tools/protocol_map.py --check` passed; `tools/TEST_YOUR_CODE_FAST.sh` passed (QUICK 936 passed, 0 failed; SCENARIO TESTS 965 + 1229 = 2194 passed, 0 failed; PROPERTY TESTS 105 passed, 0 failed; TOOL CONTEXT TESTS 220 passed, 0 failed; all dense + affected feature suites 0 failed).
