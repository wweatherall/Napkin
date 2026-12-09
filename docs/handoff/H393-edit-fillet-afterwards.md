### H393 — Change a fillet or chamfer afterwards: Properties, and clicking a rounded corner again in the tool (T321)

Author: Claude (integrator) | Date: 2026-12-09 | Status: open | For: large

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
